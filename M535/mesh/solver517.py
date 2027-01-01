"""Shared FP64 v1912 dictionaries, force extraction and field checks. Native runtime in native520.py."""

from pathlib import Path
import io, json, hashlib, math, re, shutil, subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
RHO, ALPHA, GUST = 1.204, math.radians(2.0), 30 / 3.6


class SolveReject(ValueError):
    """A failed physical/numerical screen, distinct from a runtime failure."""


def _require(value, reason):
    if not value:
        raise RuntimeError(reason)


def _hash(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _dictionary(name, content):
    return (
        "FoamFile\n{ version 2.0; format ascii; class dictionary; object "
        + name
        + "; }\n"
        + content
    )


def _field(path, value, dimensions, far, outlet, wall, mid):
    cls = "volVectorField" if path.name == "U" else "volScalarField"
    txt = f"""FoamFile
{{ version 2.0; format ascii; class {cls}; object {path.name}; }}
dimensions [{dimensions}]; internalField uniform {value};
boundaryField
{{
 far {{{far}}}
 outlet {{{outlet}}}
 {mid}
 body {{{wall}}}
}}
"""
    path.write_text(txt)


def _prepare(root, condition, steps):
    _require(type(steps) is int and steps > 0, "Invalid iteration count")
    _require(
        condition in ("cruise", "minus", "plus", "trim", "tailwind", "port", "starboard"),
        "Unknown condition",
    )
    case = root / "case"
    pm = case / "constant/polyMesh"
    full = condition in ("port", "starboard")
    _require(
        not (case / "postProcessing").exists()
        and not any(
            p.name != "0" and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", p.name) for p in case.iterdir()
        ),
        "OpenFOAM needs a fresh case directory. A result or stale field was found.",
    )
    with (pm / "owner").open("rb") as stream:
        cells = int(re.search(rb"nCells:\s*(\d+)", stream.read(2048))[1])
    boundary = (pm / "boundary").read_text()

    def faces(tag):
        m = re.search(r"\b" + tag + r"\s*\{[^}]*nFaces\s+(\d+);", boundary)
        return int(m[1]) if m else 0

    _require(
        all(faces(t) > 0 for t in ("body", "far", "outlet")) and (faces("mid") == 0) == full,
        "Wind case needs a connected full mesh. Axial case needs a half mesh.",
    )
    mid = "mid {type symmetry;}" if re.search(r"\bmid\s*\{", boundary) else ""
    cg = np.asarray(json.loads((root / "mass.json").read_text())["cg"], dtype=float) * 0.001
    _require(cg.shape == (3,) and np.isfinite(cg).all(), "Invalid CG")
    cg[1] = 0.0
    axial = 15 - GUST if condition == "tailwind" else 15.0
    lateral = {"port": GUST, "starboard": -GUST}.get(condition, 0.0)
    alpha = (
        math.radians(float(json.loads((root / "op.json").read_text())["alpha"]))
        if (root / "op.json").exists()
        else ALPHA
    )
    vel = np.array([axial * math.cos(alpha), lateral, axial * math.sin(alpha)])
    speed = np.linalg.norm(vel)
    velocity = "(" + " ".join(format(float(v), ".16g") for v in vel) + ")"

    def fixed(v):
        return "type fixedValue; value uniform " + v + ";"

    def freestream(t, v):
        return "type " + t + "; freestreamValue uniform " + v + "; value uniform " + v + ";"

    zero = "type zeroGradient;"
    # Use the directional freestreamVelocity/freestreamPressure pair.
    _field(
        case / "0/U",
        velocity,
        "0 1 -1 0 0 0 0",
        freestream("freestreamVelocity", velocity) if full else fixed(velocity),
        zero,
        "type noSlip;",
        mid,
    )
    _field(
        case / "0/p",
        "0",
        "0 2 -2 0 0 0 0",
        freestream("freestreamPressure", "0") if full else zero,
        fixed("0"),
        zero,
        mid,
    )
    for name, value, dim, wall in [
        ("k", 0.03375 * (speed / 15) ** 2, "0 2 -2 0 0 0 0", "kqRWallFunction"),
        ("omega", 15.65 * speed / 15, "0 0 -1 0 0 0 0", "omegaWallFunction"),
    ]:
        v = format(float(value), ".16g")
        _field(
            case / "0" / name,
            v,
            dim,
            freestream("freestream", v) if full else fixed(v),
            zero,
            f"type {wall}; value uniform {v};",
            mid,
        )
    calc = "type calculated; value uniform 0;"
    _field(
        case / "0/nut",
        "0",
        "0 2 -1 0 0 0 0",
        calc,
        calc,
        "type nutkWallFunction; value uniform 0;",
        mid,
    )
    (case / "system/controlDict").write_text(
        _dictionary(
            "controlDict",
            f"""
application simpleFoam;
startFrom startTime; startTime 0; stopAt endTime; endTime {steps}; deltaT 1;
writeControl timeStep; writeInterval {steps}; purgeWrite 0; writeFormat binary; writePrecision 12; runTimeModifiable false;
functions
{{
 loads
 {{
  type forces; libs ("libforces.so"); patches (body); rho rhoInf; rhoInf {RHO};
  CofR ({cg[0]:.16g} 0 {cg[2]:.16g});
  writeControl timeStep; writeInterval 1;
 }}
}}
""",
        )
    )
    pressure = re.search(r"\bp\s*\{([^{}]+)\}", (case / "system/fvSolution").read_text())
    _require(
        pressure
        and "solver GAMG;" in pressure[1]
        and "relTol 0.01;" in pressure[1]
        and "tolerance 1e-7;" in pressure[1],
        "Expected GAMG with relTol 0.01 and tolerance 1e−7",
    )
    return dict(
        cells=cells,
        condition=condition,
        steps=steps,
        velocity=vel.tolist(),
        full=full,
        cg_m=cg.tolist(),
        rho=RHO,
        pressure_relTol=0.01,
    )


def _probe_case(root, foam_env):
    # A tiny duct with a no-slip lower wall exercises SST and the same load object.
    case = root / "case"
    shutil.copytree(HERE / "base", case)
    (root / "mass.json").write_text('{"cg":[50,0,0]}')
    (case / "system/blockMeshDict").write_text(
        _dictionary(
            "blockMeshDict",
            """
scale 1;
vertices ((0 0 0)(1 0 0)(1 0.5 0)(0 0.5 0)(0 0 0.5)(1 0 0.5)(1 0.5 0.5)(0 0.5 0.5));
blocks (hex (0 1 2 3 4 5 6 7) (32 20 20) simpleGrading (1 1 1)); edges ();
boundary (
far {type patch; faces ((0 4 7 3)(4 5 6 7)(3 7 6 2));}
outlet {type patch; faces ((1 2 6 5));}
mid {type symmetry; faces ((0 1 5 4));}
body {type wall; faces ((0 3 2 1));}
);
""",
        )
    )
    with (root / "block.log").open("wb") as log:
        subprocess.run(
            ["blockMesh"], cwd=case, env=foam_env, stdout=log, stderr=subprocess.STDOUT, check=True
        )
    return _prepare(root, "cruise", 2)


def _array(path, dtype="<i4", count=1, offset=0, field=False):
    with path.open("rb") as f:
        f.seek(offset)
        head = f.read(2048)
        if not offset:
            _require(
                b"LSB;label=32;scalar=64" in head and re.search(rb"format\s+binary;", head),
                "Unverified double precision field or mesh " + str(path),
            )
        pattern = rb"internalField\s+nonuniform\s+List<\w+>\s+" if field else rb"(?:^|\s)"
        m = re.search(pattern + rb"(\d+)\s*\(", head)
        _require(m, "Unexpected field or mesh array " + str(path))
        n = int(m[1])
        start = offset + m.end()
        end = start + n * count * np.dtype(dtype).itemsize
        f.seek(end)
        _require(n > 0 and f.read(1) == b")", "Truncated field or mesh data " + str(path))
    shape = (n, count) if count > 1 else (n,)
    return np.memmap(path, dtype=dtype, mode="r", offset=start, shape=shape), end + 1


def _loadrecord(path, spec):
    raw = path.read_text()
    center = re.search(r"#\s*CofR\s*:\s*\(([^)]+)\)", raw)
    _require(
        center and np.allclose(np.fromstring(center[1], sep=" "), spec["cg_m"], rtol=0, atol=1e-10),
        "Moment reference did not match the centerline CG",
    )
    _require(
        "(total_x total_y total_z)" in raw
        and "(pressure_x pressure_y pressure_z)" in raw
        and "(viscous_x viscous_y viscous_z)" in raw,
        "Unexpected force columns",
    )
    data = np.loadtxt(io.StringIO(raw.translate(str.maketrans("()", "  "))), ndmin=2)
    n = spec["steps"]
    _require(
        data.shape == (n, 10) and np.array_equal(data[:, 0], np.arange(1, n + 1)),
        "Incomplete or stale force history",
    )
    if not np.isfinite(data).all():
        raise SolveReject("Nonfinite force samples")
    _require(
        np.allclose(data[:, 1:4], data[:, 4:7] + data[:, 7:10], rtol=1e-7, atol=1e-8),
        "Pressure and viscous loads do not sum to the total",
    )
    return data


def _pressure_check(pm, p, cg, expected):
    """Integrate pressure alone on the actual final wall at the same CofR as the force function."""
    body = re.search(r"\bbody\s*\{([^{}]*)\}", (pm / "boundary").read_text())[1]
    i = int(re.search(r"startFace\s+(\d+)", body)[1])
    j = i + int(re.search(r"nFaces\s+(\d+)", body)[1])
    owner = _array(pm / "owner")[0][i:j]
    vert = _array(pm / "points", "<f8", 3)[0]
    offs, end = _array(pm / "faces")
    points = _array(pm / "faces", offset=end)[0]
    off = offs[i : j + 1] - offs[i]
    start = off[:-1]
    counts = np.diff(off)
    a = vert[points[offs[i] : offs[j]]]
    b = np.roll(a, -1, axis=0)
    b[off[1:] - 1] = a[start]
    ref = np.repeat(np.add.reduceat(a, start, axis=0) / counts[:, None], counts, axis=0)
    cross = np.cross(a - ref, b - ref)
    area = np.add.reduceat(cross, start, axis=0) * 0.5
    weights = np.linalg.norm(cross, axis=1)[:, None]
    center = np.add.reduceat((a + b + ref) * weights, start, axis=0) / (
        3 * np.add.reduceat(weights, start, axis=0)
    )
    force = area * (RHO * p[owner, None])
    result = np.r_[force.sum(axis=0), np.cross(center - cg, force).sum(axis=0)]
    diff = np.abs(result - expected)
    if not np.isfinite(diff).all() or np.any(diff > 2e-5 + 1e-6 * np.abs(expected)):
        raise SolveReject("Pressure integral differs from the logged split. " + str(diff))
    return dict(
        final_force_max_error_N=float(diff[:3].max()),
        final_moment_max_error_Nm=float(diff[3:].max()),
    )


def _diagnostics(root, spec, txt):
    case = root / "case"
    path = case / str(spec["steps"])
    for name in ("U", "k", "omega", "nut", "phi", "p"):
        q = _array(path / name, "<f8", 3 if name == "U" else 1, field=True)[0]
        if name != "phi":
            _require(len(q) == spec["cells"], "Cell count mismatch in " + name)
        if not np.isfinite(q).all():
            raise SolveReject("Nonfinite internal field " + name)
    loc = case / "postProcessing/loads/0"
    f, m = (_loadrecord(loc / (n + ".dat"), spec) for n in ("force", "moment"))
    pressure = _pressure_check(
        case / "constant/polyMesh", q, np.array(spec["cg_m"]), np.r_[f[-1, 4:7], m[-1, 4:7]]
    )
    local = np.array(re.findall(r"sum local = ([^,]+)", txt), dtype=float)
    _require(len(local) == spec["steps"], "Incomplete continuity log")
    if not np.isfinite(local).all() or (spec["steps"] >= 80 and abs(local[-1]) > 1e-3):
        raise SolveReject("Large or nonfinite final local continuity error")
    force, moment = f[:, 1:4].copy(), m[:, 1:4].copy()
    if not spec["full"]:
        # Lateral force and roll/yaw cancel by symmetry about the centerline.
        force[:, 1] = 0.0
        moment[:, [0, 2]] = 0.0
        force *= 2
        moment *= 2
    u = np.array(spec["velocity"])
    alpha = math.atan2(u[2], u[0])
    lift = force @ np.array([-math.sin(alpha), 0.0, math.cos(alpha)])
    drag = force @ (u / np.linalg.norm(u))
    trace = np.column_stack([f[:, 0], lift, drag, force[:, 1], moment])
    _require(np.isfinite(trace).all(), "Bad dimensional force projection")
    return dict(
        **spec,
        **pressure,
        trace=trace.tolist(),
        final_local=float(local[-1]),
        peak_local=float(np.abs(local).max()),
        fp64=True,
    )
