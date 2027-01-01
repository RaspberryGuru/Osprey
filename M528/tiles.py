"""Independent M5.25 geometry cache probe. Millimetres, starboard half."""

import json
from time import perf_counter as now
from native import F, I, ROOT, np

MODEL = json.loads((ROOT / "G025.json").read_text())


def rotation(x, y, z):
    a, b, c = np.cos([x, y, z])
    d, e, f = np.sin([x, y, z])
    return (
        np.array([[1, 0, 0], [0, a, -d], [0, d, a]])
        @ np.array([[b, 0, e], [0, 1, 0], [-e, 0, b]])
        @ np.array([[c, -f, 0], [f, c, 0], [0, 0, 1]])
    )


def parts(params):
    pieces = {}
    sections = []

    def add(name, k, lo, hi, cut=False):
        b = np.zeros((7, 4), F)
        b[0, :3], b[1, :3] = lo, hi
        b[0, 3], b[1, 3] = k, (-1 if cut else 1)
        pieces[name] = b
        return b

    def box(name, c, size, r, rot):
        half = np.array(size) * 0.5
        a = np.abs(rot) @ half
        b = add(name, 1, c - a, c + a)
        b[2, :3], b[2, 3], b[3, :3], b[4:, :3] = c, min(r, min(half) * 0.96), half, rot.T

    def tube(name, x, y, r):
        x, y = np.array(x), np.array(y)
        d = y - x
        L = np.linalg.norm(d)
        b = add(name, 2, np.minimum(x, y) - r, np.maximum(x, y) + r)
        b[2, :3], b[2, 3], b[3, :3], b[3, 3] = (x + y) / 2, r, d / L, L / 2

    for p in MODEL["parts"]:
        name = p["name"]
        g = p["group"]
        if g in ["detail", "spar", "payload"] or "Blade" in name or name.startswith("Port_"):
            continue
        shift = (
            np.array([params.get("camera", 0), 0.0, params.get("recess", 0)])
            if g == "camera"
            else np.zeros(3)
        )
        if p["type"] == "loft":
            a = np.array(p["sections"])
            axis = int(g == "wing")
            if axis:
                a[:, :, 1] *= params.get("span", 1800) / 1800
                a[:, :, 2] += params.get("tip", 0) * (a[:, :, 1] / 900) ** 4
            else:
                a[:, :, 1] *= 1 + params.get("nose", 0) * np.clip(-a[:, :, 0] / 500, 0, 1)
            b = add(name, 0, a.min((0, 1)), a.max((0, 1)))
            b[2] = axis, len(sections), a.shape[1], a.shape[0]
            sections.extend(a[:, :, [1, 0, 2] if axis else [0, 1, 2]].reshape(-1, 3))
        elif p["type"] == "tube":
            tube(
                name,
                p["a"] + shift,
                p["b"] + shift,
                p["r"] * (params.get("nacelle", 1.0) if name.endswith("Nacelle") else 1.0),
            )
        elif p["type"] == "box":
            s = np.array(p["size"], float)
            c = p["c"] + shift
            rot = rotation(*p["rotation"])
            r = p["fillet"]
            if "Skid_Post" in name:
                s[2] += 0.4
                r = 2.9
            if "Bridge_Fairing" in name:
                s[2] += 0.3
            if g in ("rudder", "elevator"):
                s[0] += 6
                c -= rot[:, 0] * 3
            if g == "rudder":
                dx = params.get("rudder", 0)
                s[0] += dx
                c[0] += dx / 2
            if g == "elevator":
                extra = rotation(0, np.radians(params.get("elevator", 0)), 0)
                pivot = c - rot[:, 0] * (s[0] / 2 - 3)
                c = pivot + extra @ (c - pivot)
                rot = extra @ rot
            box(name, c, s, r, rot)
        else:
            raise ValueError(name)
    if "fin" in params:
        for i, y in enumerate((18, 42)):
            box("Fin" + str(i), np.array([params["fin"], y, -185]), [74, 8, 40], 3, np.eye(3))
    if "duct" in params:
        # Short through-passage in the lower nose, before the avionics volume.
        x = np.array([-558.0, 0.0, params.get("inletZ", -129)])
        y = np.array([-220.0, 0.0, -201])
        path = [x, y]
        if params.get("two_port"):
            path = np.array([[-498, 0, -175], [-423, 0, -123], [-315, 0, -125], [-211, 0, -221]], float)
        for k, (x, y) in enumerate(zip(path, path[1:])):
            L = np.linalg.norm(y - x)
            b = add("Inlet" + str(k), 3, np.minimum(x, y) - 40, np.maximum(x, y) + 40, True)
            b[2, :3], b[2, 3], b[3, :3], b[3, 3], b[4, 0] = x, params["duct"], (y - x) / L, L, 0.60
    return pieces, np.pad(np.array(sections, F), ((0, 0), (0, 1)))


class Grid:
    def __init__(self, h):
        self.h = h
        self.origin = np.array([-592.231, 0, -304.317], F)
        self.n = np.ceil((np.array([945, 962, 110]) - self.origin) / h / 8).astype(int)
        self.xyz = np.indices(self.n).reshape(3, -1).T * (8 * h) + self.origin

    def mask(self, items):
        # A far block is implicit +band, near blocks store 8^3 individual nodes.
        mask = np.zeros(len(self.xyz), bool)
        for item in items:
            mask |= np.all(
                (self.xyz <= item[1, :3] + 1.5 * self.h + 0.01)
                & (self.xyz >= item[0, :3] - 8.5 * self.h - 0.01),
                axis=1,
            )
        return mask


def changed(before, after, r0, r1):
    out = []
    for k in set(before) | set(after):
        a, b = before.get(k), after.get(k)
        if a is not None and b is not None and np.array_equal(a, b):
            if a[0, 3] != 0:
                continue
            _, i, n, m = a[2].astype(int)
            if np.array_equal(r0[i : i + n * m], r1[i : i + n * m]):
                continue
        out.extend(x for x in (a, b) if x is not None)
    return out


MUTANTS = [
    dict(camera=38, recess=5),
    dict(fin=60, duct=16, two_port=True),
    dict(elevator=2, rudder=9),
    dict(tip=-15, span=1700),
]


def probe(g, pool):
    grid = Grid(8)
    base, rings = parts({})
    parent_ids = np.flatnonzero(grid.mask(base.values()))
    slots = np.zeros(len(grid.xyz), I)
    slots[parent_ids] = -np.arange(1, len(parent_ids) + 1)
    table = g.temp(rings)

    def evaluate(shape, section, ids, clean=False):
        start = now()
        tiles = np.empty((len(ids), 4), F)
        tiles[:, :3] = grid.xyz[ids]
        tiles[:, 3] = grid.h
        rb = table if not clean and np.array_equal(section, rings) else g.temp(section)
        values = g.temp(len(ids) * 512)
        g.run(
            [
                g.kernel(
                    "geometry",
                    512 * len(ids),
                    g.temp(np.stack(list(shape.values()))),
                    rb,
                    g.temp(tiles),
                    values,
                )
            ]
        )
        g.q.on_submitted_work_done_sync()
        return values, now() - start

    parent, base_s = evaluate(base, rings, parent_ids)

    def prepare(params):
        p, r = parts(params)
        all_ids = np.flatnonzero(grid.mask(p.values()))
        edits = grid.mask(changed(base, p, rings, r))
        dirty = edits[all_ids]
        lookup = slots[all_ids].copy()
        if (lookup[~dirty] >= 0).any():
            raise ValueError("Missing cache dependency")
        lookup[dirty] = np.arange(dirty.sum())
        return p, r, all_ids, all_ids[dirty], lookup

    results = []
    for params, (p, r, all_ids, edited, lookup) in zip(MUTANTS, pool.map(prepare, MUTANTS)):
        delta, patch_s = evaluate(p, r, edited)
        full, fresh_s = evaluate(p, r, all_ids, True)
        counter = g.temp(1)
        g.run([g.kernel("overlay", 512 * len(all_ids), parent, delta, g.temp(lookup), full, counter)])
        errors = int(g.read(counter, I)[0])
        if errors:
            raise ArithmeticError(f"{errors} different geometry sample bits")
        results.append(
            dict(
                edit=params,
                total=len(all_ids),
                rebuilt=len(edited),
                patch_s=patch_s,
                fresh_s=fresh_s,
                mismatches=errors,
            )
        )
    return dict(parent_tiles=len(parent_ids), parent_s=base_s, spacing_mm=8, variants=results)
