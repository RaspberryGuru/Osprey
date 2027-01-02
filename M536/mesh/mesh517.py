"""M5.17 | Fresh geometry, surface coverage checks, refined wake and wind grids.
v1912 binary, little endian, scalar64 and label32. Delta is positive down.
"""

import hashlib, json, math, re, shutil, subprocess, time
from pathlib import Path
import numpy as np
import evidence

home = Path(__file__).resolve().parent


class MeshReject(ValueError):
    """A geometry or mesh unsuitable for ranking."""


def require(ok, msg):
    if not ok:
        raise MeshReject(msg)


def run(root, env, key, cmd):
    case = root / "case"
    with (root / (key + ".log")).open("wb") as log:
        result = subprocess.run(cmd, cwd=case, env=env, stdout=log, stderr=subprocess.STDOUT)
    text = (root / (key + ".log")).read_text(errors="replace")
    if result.returncode:
        detail = evidence.command_failure(cmd, result.returncode, text)
        evidence.save(root / "failure.json", detail)
        msg = f"{cmd[0]} exit {result.returncode}: " + detail["first_error"]
        if result.returncode in (-9, 137, 126, 127) or re.search(
            r"bad_alloc|error while loading shared libraries|cannot open shared object|not found in dictionary|FOAM FATAL IO|No space left|Permission denied|cannot find file|cannot open file|cannot open include file",
            text,
            re.I,
        ):
            raise RuntimeError(msg)
        raise MeshReject(msg)
    return text


def checked_skin(root, env, model):
    from airskin import airskin

    case = root / "case"
    dest = case / "constant/triSurface/body.stl"
    dest.parent.mkdir(exist_ok=True)
    # Retry small physical tolerances (0 through 0.12 mm) at boolean seams.
    # G025 was calibrated on the 0.001 mm tessellation. Reproduce that
    # surface independently of v1912's platform-dependent ray test.
    tolerances = (0.02, 0.01, 0.005, 0.001, 0.12, 0.035, 0.055, 0.08, 0.003, 0.0005, 0.0)
    if model.get("id") == "G025":
        tolerances = (0.001,) + tuple(t for t in tolerances if t != 0.001)
    errors = []
    for tol in tolerances:
        try:
            info = airskin(model, dest, tol)
        except (AssertionError, ValueError, RuntimeError) as exc:
            raise MeshReject("Boolean skin " + str(exc)) from exc
        require(info["closed_components"] == 1, "Disconnected skin or cavity")
        try:
            info["validation"] = validate_skin(root, env, info["faces"])
        except MeshReject as exc:
            errors.append(dict(simplify_mm=tol, reason=str(exc)[-250:]))
            continue
        info["rejected_attempts"] = errors
        (root / "surface.json").write_text(json.dumps(info))
        return info
    (root / "surface.json").write_text(json.dumps(dict(rejected_attempts=errors)))
    reasons = list(dict.fromkeys(row["reason"] for row in errors))
    raise MeshReject(f"Skin rejected at {len(errors)} tolerances · " + " / ".join(reasons)[:330])


def level_gaps(pm):
    level = split._read(pm / "cellLevel")
    nei = split._read(pm / "neighbour")
    own = split._read(pm / "owner")[: len(nei)]
    return np.flatnonzero(abs(level[own] - level[nei]) > 1)


def balance_rebuild(root, env, model, gaps):
    """Regenerate from the same surface. Never relabel a cell or edit a wall."""
    case = root / "case"
    pm = case / "constant/polyMesh"
    require(0 < len(gaps) <= 64, "Nonlocal 2:1 refinement conflict")
    a, b = split._faces(pm)
    points = split._points(pm)
    levels = split._read(pm / "cellLevel")
    own = split._read(pm / "owner")
    nei = split._read(pm / "neighbour")
    boxes = {}
    for i in gaps:
        center = points[b[a[i] : a[i + 1]]].mean(axis=0) * 1000
        target = int(max(levels[own[i]], levels[nei[i]]))
        key = tuple(np.rint(center / 10).astype(int))
        boxes[key] = max(target, boxes.get(key, 0))
    require(len(boxes) <= 12, "Too many separate refinement conflicts")
    patches = [(np.asarray(pos) * 10, level) for pos, level in boxes.items()]
    evidence.save(
        root / "rebalance.json",
        dict(faces=len(gaps), patches=[(c.tolist(), k) for c, k in patches]),
    )
    print("  Rebuilding transition around", len(gaps), "unbalanced faces", flush=True)
    dictionaries(case, model, patches)
    (root / "mesh.log").replace(root / "mesh-before.log")
    shutil.rmtree(pm)
    run(root, env, "block", ["blockMesh"])
    text = run(root, env, "mesh", ["snappyHexMesh", "-overwrite"])
    require(not len(level_gaps(pm)), "2:1 level conflict persists after local rebuild")
    return text


def surface(root, env, model, on_skin=None):
    info = checked_skin(root, env, model)
    if on_skin is not None:
        on_skin(info)
    case = root / "case"
    dictionaries(case, model)
    run(root, env, "block", ["blockMesh"])
    txt = run(root, env, "mesh", ["snappyHexMesh", "-overwrite"])
    gaps = level_gaps(case / "constant/polyMesh")
    if gaps.size:
        txt = balance_rebuild(root, env, model, gaps)
    require("Finished meshing without any errors" in txt, "snappyHexMesh geometry defects")
    n = re.findall(r"Number of intersected edges\s*:\s*(\d+)", txt.split("Initial mesh :")[0])
    require(n and int(n[-1]) > 0, "Base grid missed skin")
    return dict(
        skin_sha256=info["sha256"],
        simplify_mm=info["simplify_mm"],
        initial_intersections=int(n[-1]),
    )


def validate_skin(root, env, expected_faces):
    """Keep OpenFOAM topology gates. Require exact predicates on every parsed surface.

    The stock v1912 self-intersection test reports different answers for
    identical input on amd64 and arm64. Log its answer on both platforms.
    Use the same triSurface reader as snappyHexMesh, then round-trip its
    scalar64 coordinates with 17 significant digits and preserve indexing.
    """
    src = "constant/triSurface/body.stl"
    txt = run(root, env, "surface", ["surfaceCheck", "-checkSelfIntersection", src])
    require("Surface has no illegal triangles." in txt, "OpenFOAM illegal triangles")
    require("Surface is closed." in txt, "OpenFOAM open surface")
    require(re.search(r"Number of unconnected parts\s*:\s*1\s", txt), "OpenFOAM disconnected skin")
    require(
        re.search(r"Number of zones \(connected area with consistent normal\)\s*:\s*1\s", txt),
        "OpenFOAM inconsistent normals",
    )
    n = re.search(r"(?m)^Triangles\s*:\s*(\d+)\s", txt)
    require(n and int(n[1]) == expected_faces, "OpenFOAM face count mismatch")
    advisory = re.search(r"Surface is self-intersecting at (\d+) locations?", txt)
    if not advisory and "Surface is not self-intersecting" not in txt:
        raise RuntimeError("Incomplete OpenFOAM surface diagnostic")
    obj = root / "case" / "verify520.obj"
    try:
        run(root, env, "surfaceConvert", ["surfaceConvert", "-precision", "17", src, obj.name])
        check = subprocess.run(
            ["ospreySurfaceCheck", obj.name, str(expected_faces)],
            cwd=root / "case",
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        (root / "predicates.log").write_text(check.stdout)
        if check.returncode == 2:
            raise MeshReject("CGAL " + check.stdout.strip()[-200:])
        if check.returncode or check.stdout.strip() != f"CGAL clean {expected_faces}":
            raise RuntimeError(f"Surface verifier error {check.returncode}: {check.stdout[-180:]}")
    finally:
        obj.unlink(missing_ok=True)
    return dict(
        openfoam_topology="closed, connected, consistently oriented",
        openfoam_intersection_reports=int(advisory[1]) if advisory else 0,
        cgal_self_intersections=0,
        checked_faces=expected_faces,
    )


def dictionaries(case, model, patches=()):
    p = model["p"]
    sysdir = case / "system"

    def vec(a):
        return "(" + " ".join("%.11g" % float(k) for k in a) + ")"

    def head(n):
        return "FoamFile\n{ version 2.0; format ascii; class dictionary; object " + n + "; }\n"

    regions = []
    levels = []

    def region(s, a, b, n):
        regions.append(
            s
            + " {type searchableBox; min "
            + vec(np.array(a) * 0.001)
            + "; max "
            + vec(np.array(b) * 0.001)
            + ";}"
        )
        levels.append(s + " {mode inside; levels ((1e15 " + str(n - 1) + "));}")

    B = p["boom"]
    T = p["tailX"]
    S = p["span"] / 2
    Z = p["tailZ"]
    Y = p["station"]
    R = p["rearX"]
    region("seed", [-650, -90, -420], [1530, 1120, 420], 2)
    region("aft", [220, -50, -172], [1480, S + 110, 75], 4)
    region("tailFlow", [400, -50, -128], [1240, B + 80, 20], 5)
    region("tipFlow", [155, S - 105, -100], [1080, S + 78, 100], 5)
    region(
        "bodyNear",
        [min(-545, -535 - 214 * (p["nose"] - 1)), -10, -210],
        [max(475, 475 + 166 * (p["after"] - 1)), 120, 5],
        5,
    )
    region("shoulder", [-186, 60, -128], [366, 210, 5], 6)
    region("wing", [-30, 125, -104], [350, S + 22, 10], 5)
    region("wingtip", [-15, S * 0.85, -90], [310, S + 10, 23], 6)
    region(
        "tail",
        [T - max(51, p["tailChord"] * 0.51), -20, Z - 18],
        [T + max(85, p["tailChord"] * 0.85), B + 8, Z + 15],
        7,
    )
    region(
        "fin",
        [T - 54, B - 15, -99],
        [T + max(115, 81 + p["rudder"]), B + 15, max(Z + 170, p["fin"] - 58)],
        7,
    )
    region("supports", [-128, B - 24, -109], [T + 15, B + 24, -50], 6)
    region(
        "engine",
        [min(-250, p["pivotX"] - 126), Y - 42, min(-110, p["pivotZ"] - 32)],
        [150, Y + 42, max(-6, p["pivotZ"] + 24)],
        6,
    )
    region("bridge", [R - 32, -30, -106], [R + 30, B + 19, 11], 6)
    region("landing", [-200, 65, -275], [200, 110, -155], 6)
    # Resolve 12–22 mm bores with ~2 mm cells, mouths and vane edges with ~1 mm cells.
    for j, path in enumerate(model.get("ductPaths", [])):
        curve = np.array(path, float)
        if curve[:, 1].max() < 0:
            continue
        for k in range(0, len(curve) - 1, 8):
            a = curve[k : k + 9]
            pad = np.column_stack((np.full(len(a), 6), a[:, 3:5] / 2 + 7))
            region("bore%d_%d" % (j, k), (a[:, :3] - pad).min(0), (a[:, :3] + pad).max(0), 8)
        for i, t in enumerate((curve[0], curve[-1])):
            pad = np.array([12, t[3] * 0.5 + 7, t[4] * 0.5 + 9])
            region("lip%d_%d" % (j, i), t[:3] - pad, t[:3] + pad, 9)
    for i, part in enumerate(model["parts"]):
        if part["group"] == "fins":
            a = np.array(part["sections"]).reshape(-1, 3)
            if a[:, 1].max() < 0:
                continue
            region("vane%d" % i, a.min(0) - 5, a.max(0) + 5, 9)
    x, y, z = model["belly"]["cameraPoint"]
    region("camera", [x - 39, -10, z - 37], [x + 37, 46, z + 42], 7)
    wing = next(q for q in model["parts"] if q["name"] == "Starboard_Wing")
    sec = np.array(wing["sections"])
    for j, (lo, hi) in enumerate(
        zip(np.linspace(195, S * 0.89, 8)[:-1], np.linspace(195, S * 0.89, 8)[1:])
    ):
        for idx, tag in ((0, "trail"), (len(sec[0]) // 2, "lead")):
            strip = np.array(
                [
                    [np.interp(y, sec[:, 0, 1], sec[:, idx, k]) for k in range(3)]
                    for y in [lo, (lo + hi) / 2, hi]
                ]
            )
            region(tag + str(j), strip.min(0) - [13, 2, 9], strip.max(0) + [13, 2, 9], 7)
    for i, (center, level) in enumerate(patches):
        region("smoothJoin" + str(i), center - 14, center + 14, level + 1)
    sn = (
        head("snappyHexMeshDict")
        + """castellatedMesh true; snap true; addLayers true;
    geometry {body.stl {type triSurfaceMesh; name body;}
    """
        + "\n".join(regions)
        + """
    }
    castellatedMeshControls {
    maxLocalCells 1500000; maxGlobalCells 1500000; minRefinementCells 0; nCellsBetweenLevels 3; features ();
    refinementSurfaces {body {level (5 5); patchInfo {type wall;}}}
    resolveFeatureAngle 35; refinementRegions {
    """
        + "\n".join(levels)
        + """
    } locationInMesh (-1.13 0.217 0.115); allowFreeStandingZoneFaces true;
    }
    """
        + (home / "snap.inc").read_text()
    )
    (sysdir / "snappyHexMeshDict").write_text(sn)


import split517 as split


def wall(pm):
    n, i = split._body(pm)
    off, ids = split._faces(pm)
    return np.diff(off[i : i + n + 1]), split._points(pm)[ids[off[i] : off[i + n]]]


def body_target(pm):
    lev = split._read(pm / "cellLevel")
    n, i = split._body(pm)
    owners = split._read(pm / "owner")[i : i + n]
    require(len(owners) == n and n > 2500, "Missing or unexpectedly small body")
    misses = np.count_nonzero(lev[owners] < 5)
    require(not misses, f"{misses} wall faces coarser than 7.8125 mm")
    return n


def refine(root, env, pm, selected, log, balanced):
    (pm / "sets").mkdir(exist_ok=True)
    (pm / "sets/wakeCells").write_text(
        "FoamFile {version 2.0;format ascii;class cellSet;object wakeCells;}\n"
        + str(len(selected))
        + "\n(\n"
        + "\n".join(map(str, selected))
        + "\n)\n"
    )
    run(
        root,
        env,
        log,
        ["refineHexMesh", "-overwrite"] + (["-minSet"] if balanced else []) + ["wakeCells"],
    )


def wake(root, env, p):
    pm = root / "case/constant/polyMesh"
    base = wall(pm)
    n0 = split._cells(pm)
    selected = split.select(pm, p)
    require(len(selected) > 0, "Empty wake")
    refine(root, env, pm, selected, "refine", True)
    require(split._cells(pm) == n0 + 7 * len(selected), "Unexpected split count")
    require(
        all(np.array_equal(a, b) for a, b in zip(base, wall(pm))), "Wake refinement moved a wall"
    )
    return {"surface_cells": n0, "wake_splits": len(selected)}


def full_wind(root, env, p):
    case = root / "case"
    pm = case / "constant/polyMesh"
    base = wall(pm)
    splits = []
    for i in range(6):
        s = split.swept(pm, p)
        if not len(s):
            break
        n0 = split._cells(pm)
        refine(root, env, pm, s, "corridor" + str(i), False)
        splits.append((split._cells(pm) - n0) // 7)
    else:
        raise MeshReject("Wind corridor incomplete")
    require(
        all(np.array_equal(a, b) for a, b in zip(base, wall(pm))), "Lateral refinement moved a wall"
    )
    n_half = split._cells(pm)
    nwall = body_target(pm)
    # Remove all half-mesh metadata before mirrorMesh. It is invalid after mirroring.
    for f in pm.iterdir():
        if f.name not in ("points", "owner", "neighbour", "boundary", "faces"):
            if f.is_dir():
                shutil.rmtree(f)
            else:
                f.unlink()
    shutil.copyfile(home / "mirrorMeshDict", case / "system/mirrorMeshDict")
    run(root, env, "mirror", ["mirrorMesh", "-overwrite"])
    n, i = split._body(pm)
    require(n == 2 * nwall and split._cells(pm) == 2 * n_half, "Connected domain cell count failed")
    require(
        re.search(r"\bmid\s*\{[^}]*nFaces\s+0;", (pm / "boundary").read_text()),
        "Symmetry faces remain active",
    )
    return {"half_before_mirror": n_half, "lateral_splits": splits, "wall_faces": n}


def rotate_elevator(pm, model, delta):
    """Rigid rotation about the Y hinge, tapered into surrounding fluid.
    Fixed control gap is sealed in mesh. The short blend near the hinge is a
    smooth approximation to avoid zero Jacobians in the original wall cells.
    """
    raw = (pm / "points").read_bytes()
    xyz, end = split._array(raw, "<f8", 3)
    xyz = xyz.reshape(-1, 3)
    hinge = np.asarray(model["hinges"]["Elevator"]["point"], float)
    x, y, z = (1000 * xyz - hinge).T
    p = model["p"]
    t = math.radians(p["tailInc"])
    dx = x * np.cos(t) - z * np.sin(t)
    dz = z * np.cos(t) + x * np.sin(t)

    def smooth(a):
        a = np.clip(a, 0, 1)
        return a * a * (3 - 2 * a)

    length = p["tailChord"] * p["elev"]
    w = smooth((dx + 3) / 5) * smooth((length + 50 - dx) / 45)
    w *= smooth((p["boom"] - 6 - abs(y)) / 10) * smooth((66 - abs(dz)) / 52)
    d = w * math.radians(delta)
    out = xyz.copy()
    out[:, 0] += (x * (np.cos(d) - 1) + z * np.sin(d)) * 0.001
    out[:, 2] += (z * (np.cos(d) - 1) - x * np.sin(d)) * 0.001
    # Check sign and effective angular displacement of actual wall nodes inside
    # the constant-deflection part of the flap. Spanwise coordinates stay fixed.
    n, i = split._body(pm)
    off, ids = split._faces(pm)
    b = np.zeros(len(x), bool)
    b[ids[off[i] : off[i + n]]] = True
    core = b & (w > 0.9999) & (dx > 0.60 * length) & (dx < length + 3) & (abs(dz) < 6)
    require(core.sum() > 20, "Insufficient flap wall points")
    moved = np.median((out[:, 2] - xyz[:, 2])[core]) * 1000
    require(not delta or delta * moved < 0, "Wrong flap motion sign")
    require(np.array_equal(out[w == 0], xyz[w == 0]), "Flap deformation leaked")
    (pm / "points").write_bytes(raw[: end - xyz.nbytes] + out.tobytes() + raw[end:])
    return {
        "elevator_deg": float(delta),
        "flap_nodes": int(core.sum()),
        "flap_median_dz_mm": float(moved),
    }


def inspect(root, env, mode, allow_relocation=False):
    pm = root / "case/constant/polyMesh"
    basic = run(root, env, "check", ["checkMesh"])
    require(
        "Mesh OK." in basic and re.search(r"Number of regions:\s+1\s", basic),
        "Standard checkMesh or connected-domain check failed: "
        + " / ".join(line for line in evidence.quality(basic) if "***" in line),
    )
    extended = run(root, env, "extended", ["checkMesh", "-allGeometry", "-allTopology"])
    cells = split._cells(pm)
    require(cells == int(re.search(r"\bcells:\s+(\d+)", basic)[1]), "Cell count mismatch")
    concave = re.search(r"Concave cells.*?number of cells: (\d+)", extended)
    nbad = re.search(r"Failed (\d+) mesh checks?", extended)
    flags = [s.strip() for s in extended.splitlines() if "***" in s and "Concave cells" not in s]
    sliver = "***Cells with small determinant" in extended
    faces = [
        name for name in ("lowQualityTetFaces", "lowWeightFaces") if ("to set " + name) in extended
    ]
    if allow_relocation and nbad and (sliver or faces):
        phase = "disk" if (root / "mesh.json").exists() else "base"
        (root / f"extended-{phase}-before.log").write_text(extended)
        import smooth87

        try:
            if sliver:
                ids = smooth87.flagged(pm)
            else:
                ids = sorted({i for name in faces for i in smooth87.flagged(pm, name)})
                if len(ids) > 40:
                    raise ValueError("Too many low quality faces")
        except (ValueError, FileNotFoundError) as exc:
            raise MeshReject("Invalid quality set: " + str(exc)) from exc
        before = (pm / "points").read_bytes()

        attempts = []
        # Retry from the original coordinates. A trial must pass every gate.
        for gain in (0.39, 0.85, 1.5) if sliver else (0.35, 0.75, 0.12):
            (pm / "points").write_bytes(before)
            try:
                rec = (smooth87.relocate if sliver else smooth87.relax_faces)(pm, ids, gain)
                checked = inspect(root, env, mode, allow_relocation=False)
            except (ValueError, np.linalg.LinAlgError) as exc:
                attempts.append(dict(gain=gain, passed=False, reason=str(exc)[:500]))
                evidence.save(root / f"relocation-{phase}.json", attempts)
                if not isinstance(exc, MeshReject):
                    break
            else:
                attempts.append(dict(**rec, passed=True))
                evidence.save(root / f"relocation-{phase}.json", attempts)
                return dict(**checked, relocation=rec)
        (pm / "points").write_bytes(before)
        raise MeshReject("Cell correction failed: " + attempts[-1]["reason"])
    require(
        "Mesh OK." in extended or (nbad and int(nbad[1]) == 1 and concave),
        "Extended mesh check: " + (" / ".join(flags) or "see saved extended check report"),
    )
    nwall = split._body(pm)[0] if mode == "wind" else body_target(pm)
    return dict(
        cells=cells,
        wall_faces=nwall,
        max_nominal_wall_mm=7.8125,
        standard_ok=True,
        extended_ok="Mesh OK." in extended,
        concave_cells=int(concave[1]) if concave else 0,
        max_nonortho=float(re.search(r"Mesh non-orthogonality Max:\s+(\S+)", basic)[1]),
        max_skew=float(re.search(r"Max skewness\s*=\s*(\S+)", basic)[1]),
        points_sha256=hashlib.sha256((pm / "points").read_bytes()).hexdigest(),
    )


def prepare(root, env, mode="cruise", baseline=None, degrees=None, on_skin=None):
    """Build a new case inside root from a neutral model, or copy the neutral
    mesh in baseline/case to a distinct destination before modifying it.
    Controls, inlet, solver dictionaries and force references must be set by
    the solver driver. Neutral CAD remains untouched in deflected cases.
    """
    start = time.monotonic()
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if mode not in ("cruise", "minus", "plus", "trim", "wind"):
        raise ValueError("Unknown meshing mode")
    case = root / "case"
    if case.exists():
        raise FileExistsError("Use a fresh mesh destination " + str(case))
    delta = {"minus": -3.0, "plus": 3.0}.get(mode, 0.0)
    if mode == "trim":
        delta = float(degrees)
        if not abs(delta) <= 6:
            raise ValueError("Trim must be within ±6 degrees")
    elif degrees is not None and float(degrees) != delta:
        raise ValueError("Use trim mode for custom elevator commands")
    if baseline is not None:
        base = Path(baseline).resolve()
        if base == root:
            raise ValueError("Derived mesh must be separate")
        if (base / "mesh.json").is_file():
            if json.loads((base / "mesh.json").read_text())["mode"] != "cruise":
                raise ValueError("Expected a neutral mesh")
        for name in ["model.json", "mass.json", "surface.json"]:
            shutil.copyfile(base / name, root / name)
    model = json.loads((root / "model.json").read_text())
    json.loads((root / "mass.json").read_text())
    p = model["p"]
    pm = case / "constant/polyMesh"
    stats = dict(
        mode=mode, elevator_deg=delta, half=mode != "wind", nominal_surface_target_mm=7.8125
    )
    shutil.copytree(home / "base", case)
    if baseline is None:
        stats.update(surface(root, env, model, on_skin))
        body_target(pm)
        stats.update(wake(root, env, p))
    else:
        shutil.copytree(base / "case/constant/polyMesh", pm, ignore=shutil.ignore_patterns("sets"))
        shutil.copytree(base / "case/constant/triSurface", case / "constant/triSurface")
        stats["skin_sha256"] = json.loads((root / "surface.json").read_text())["sha256"]
        stats["neutral_cells"] = split._cells(pm)
        body_target(pm)
    if mode == "wind":
        stats.update(full_wind(root, env, p))
    elif delta:
        stats.update(rotate_elevator(pm, model, delta))
    stats.update(inspect(root, env, mode, allow_relocation=mode == "cruise" and baseline is None))
    stats["mesh_seconds"] = round(time.monotonic() - start, 3)
    (root / "mesh.json").write_text(json.dumps(stats, indent=2, allow_nan=False))
    return stats
