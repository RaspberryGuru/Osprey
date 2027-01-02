"""Independent M5.17 geometric screening of a numeric airframe, millimetres.

    python clearance517.py MODEL.json RESULT.json

All checks are pre-FEA geometric diagnostics of the discretized model. Results
are lower bounds or station samples, not CAD tolerance or flight certification.
The swept disks use the spindle axis through the center of the pivot cylinder.
"""

import math
import copy
from functools import lru_cache
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation


def array(x):
    return np.array(x, dtype=float)


def aabb(part):
    """Axis-aligned convex envelopes of components, split at loft stations."""
    typ = part["type"]
    if typ == "tube":
        a, b = array(part["a"]), array(part["b"])
        length = np.linalg.norm(b - a)
        if length < 1e-8:
            raise ValueError("zero length tube " + part["name"])
        direction = (b - a) / length
        e = part["r"] * np.sqrt(np.maximum(1.0 - direction**2, 0.0))
        n = 1 if np.count_nonzero(abs(direction) > 1e-6) == 1 else max(1, math.ceil(length / 20))
        pts = np.linspace(a, b, n + 1)
        return np.minimum(pts[:-1], pts[1:]) - e, np.maximum(pts[:-1], pts[1:]) + e
    if typ == "box":
        c, h = array(part["c"]), array(part["size"]) / 2
        h = abs(orientation(part)) @ h
        return (c - h)[None, :], (c + h)[None, :]
    if typ == "loft":
        rings = array(part["sections"])
        low, high = rings.min(axis=1), rings.max(axis=1)
        return np.minimum(low[:-1], low[1:]), np.maximum(high[:-1], high[1:])
    raise ValueError("unknown geometry " + typ)


def limitbox(part):
    lo, hi = aabb(part)
    return lo.min(axis=0), hi.max(axis=0)


def box_sep(a, b):
    """Axis separation for overlap, Euclidean lower bound for disjoint boxes."""
    d = np.maximum(a[0] - b[1], b[0] - a[1])
    return float(np.linalg.norm(d.clip(0))) if d.max() > 0 else float(d.max())


def segment_separation(a, b, c, d):
    """Minimum distance of finite CF member axes, including endpoint cases."""
    a, b, c, d = map(array, (a, b, c, d))
    u, v = b - a, d - c

    def one(p, q, r):
        t = np.clip((p - q) @ r / (r @ r), 0.0, 1.0)
        return np.linalg.norm(p - q - t * r)

    candidates = [one(a, c, v), one(b, c, v), one(c, a, u), one(d, a, u)]
    m = np.column_stack((u, -v))
    t, _, rank, _ = np.linalg.lstsq(m, c - a, rcond=None)
    if rank == 2 and np.all((0 <= t) & (t <= 1)):
        candidates.append(np.linalg.norm(a + m @ t - c))
    return float(min(candidates))


def polygon_gap(query, poly):
    """Signed plane distance inside a simple closed station. Negative outside."""
    q = array(query).reshape((-1, 1, 2))
    a = array(poly)[None, :, :]
    v = np.roll(a, -1, axis=1) - a
    w = q - a
    t = (np.sum(w * v, axis=2) / np.maximum(np.sum(v * v, axis=2), 1.0e-16)).clip(0, 1)
    gap = np.linalg.norm(w - v * t[:, :, None], axis=2).min(axis=1)
    # Ray to +X. Endpoint rule prevents double counting shared vertices.
    dy = v[:, :, 1]
    toggle = ((a[:, :, 1] > q[:, :, 1]) != ((a + v)[:, :, 1] > q[:, :, 1])) & (
        w[:, :, 0] < w[:, :, 1] * v[:, :, 0] / np.where(dy != 0, dy, 1.0)
    )
    return np.where((np.count_nonzero(toggle, axis=1) % 2) == 1, gap, -gap)


def section_at(rings, axis, u):
    """Interpolate corresponding ring samples along a monotone station axis."""
    s = rings[:, :, axis].mean(axis=1)
    if s[0] > s[-1]:
        rings = rings[::-1]
        s = s[::-1]
    if u < s[0] - 1.0e-6 or u > s[-1] + 1.0e-6:
        return None
    j = np.clip(np.searchsorted(s, u), 1, len(s) - 1)
    f = (u - s[j - 1]) / max(1.0e-10, s[j] - s[j - 1])
    return (1 - f) * rings[j - 1] + f * rings[j]


def location_samples(stations, a, b):
    at = np.r_[a, stations[(stations > a) & (stations < b)], b]
    at = np.unique(at)
    return np.sort(np.r_[at, (at[1:] + at[:-1]) / 2])


def spar_audit(spars, wings):
    """Compare circular spars with the full wing profile, including endpoints."""
    out = []
    for rod in spars:
        a, b = map(array, (rod["a"], rod["b"]))
        y0, y1 = sorted([a[1], b[1]])
        if y1 - y0 < 1.0e-4:
            continue
        for wing in wings:
            rings = array(wing["sections"])
            y = rings[:, :, 1].mean(axis=1)
            low = max(y0, y.min())
            high = min(y1, y.max())
            if high - low < 0.1:
                continue
            at = location_samples(y, low, high)
            for pos in at:
                center = a + (b - a) * (pos - a[1]) / (b[1] - a[1])
                perim = section_at(rings, 1, pos)
                gap = polygon_gap(center[[0, 2]], perim[:, [0, 2]])[0] - rod["r"] - BORE
                out.append((float(gap), rod["name"], float(pos)))
    return min(out) if out else (None, None, None)


def inner_audit(parts):
    """Interior clearance of rectangular avionics envelopes and removal path."""
    payload = [p for p in parts if p["group"] == "payload"]
    body = next((p for p in parts if p["group"] == "hull" and p.get("inner")), None)
    cf = [p for p in parts if p["group"] in ("spar", "boom", "arm") and p["type"] == "tube"]
    fit = []
    path = []
    pairs = []
    if not body or not payload:
        return [], [], []
    rings = array(body["inner"])
    stations = rings[:, :, 0].mean(axis=1)
    for i, component in enumerate(payload):
        lo, hi = limitbox(component)
        name = component["name"]
        for other in payload[i + 1 :]:
            pairs.append((box_sep((lo, hi), limitbox(other)), name, other["name"]))
        sweep_lo = lo - [0, 0, 400]
        for tube in cf:
            lo_cf, hi_cf = limitbox(tube)
            pad = array([BORE, 0, BORE]) if tube["group"] == "spar" else 0.0
            gap = box_sep((sweep_lo, hi), (lo_cf - pad, hi_cf + pad))
            path.append((gap, name, tube["name"]))
        for x in location_samples(stations, lo[0], hi[0]):
            sec = section_at(rings, 0, x)
            if sec is None:
                fit.append((-min(abs(x - stations[0]), abs(x - stations[-1])), name, float(x)))
                continue
            # Corner containment suffices for the convex tub cross sections.
            yz = [[y, z] for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            d = polygon_gap(yz, sec[:, [1, 2]])
            fit.append((float(d.min()), name, float(x)))
    return fit, path, pairs


def disk_gaps(boxes, pivot, nose, angles_deg):
    """Projected rectangular bounds on the spindle frame of each prop.

    For each angle, every obstacle box projects into a rectangular prism in
    (axis, radial-longitudinal, lateral). Distance to this prism cannot exceed
    that to the original solid. Rigid disk displacement between samples is
    bounded by the maximum radius from the pivot times half the angle step.
    """
    lo, hi = boxes
    c = (lo + hi) * 0.5 - pivot
    h = (hi - lo) * 0.5
    angle = np.radians(angles_deg)[:, None]
    co, si = np.cos(angle), np.sin(angle)
    x, y, z = c.T
    rx, ry, rz = h.T
    axis = np.maximum(0, np.abs(-co * x + si * z - nose) - abs(co) * rx - abs(si) * rz)
    radial = np.maximum(0, np.abs(si * x + co * z) - abs(si) * rx - abs(co) * rz)
    transverse = np.maximum(0, np.abs(y) - ry)
    return axis, np.hypot(radial, transverse)


def mm(val):
    return None if val is None else round(float(val), 3)


# Dimensions match the schematic blades in engine.js. A complete revolution
# encloses their corners in this cylinder regardless of blade count.
HALF_THICKNESS = 2.5
FRONT_HALF_CHORD = 8.0
REAR_HALF_CHORD = 8.5
MOUNT_ALLOWANCE = 8.0
BORE = 0.30


def prop_pair(p):
    front = p["prop"]
    back = p.get("rearProp")
    if back is None:
        back = front
    if any(v not in range(7, 13) for v in (front, back)):
        raise ValueError("Expected integer prop diameters from 7 to 12 inches")
    if any(p.get(k, 2) not in (2, 3) for k in ("blades", "rearBlades")):
        raise ValueError("Expected 2 or 3 blades")
    return front, back


def rear_member(t):
    n = t["name"]
    return n.startswith("Rear_") or n.endswith(("_Bridge_Saddle", "_Bridge_Fairing"))


def hull_key(parts):
    return json.dumps(
        next(t["sections"] for t in parts if t["group"] == "hull"), separators=(",", ":")
    )


@lru_cache(maxsize=8)
def hull_boxes(key):
    # Enclose every linearly triangulated outer pod panel, including end caps.
    # For distant rear mounts a union of whole station boxes is sufficient.
    a = array(json.loads(key))
    lo, hi = a.min(axis=1), a.max(axis=1)
    if np.ptp(a[:, :, 0], axis=1).max() > 1e-8:
        raise ValueError("non-planar pod station")

    # Every triangle between the two constant-x rings lies inside the
    # interpolated coordinate bounds of its two endpoint stations.
    def refine(b):
        return np.vstack([np.linspace(x, y, 21) for x, y in zip(b, b[1:])])

    lo, hi = refine(lo), refine(hi)
    return np.minimum(lo[:-1], lo[1:]), np.maximum(hi[:-1], hi[1:])


def pod_bounds(key):
    lo, hi = hull_boxes(key)
    return lo.min(axis=0), hi.max(axis=0)


def mount_to_pod(key, part_json):
    # Lower bound, as the axis-aligned part envelopes include the full fillet.
    lo, hi = hull_boxes(key)
    a, b = limitbox(json.loads(part_json))
    return float(np.linalg.norm(np.maximum(0, np.maximum(a - hi, lo - b)), axis=1).min())


def disk_to_pod(key, x, z, inch):
    # Disk axis parallel to z. The distance to the union of co-enclosing
    # boxes cannot exceed the true gap to a triangulated panel.
    r = math.hypot(inch * 12.7, REAR_HALF_CHORD)
    lo, hi = hull_boxes(key)
    center = array([x, 0, z])
    d = np.maximum(0, np.maximum(lo - center, center - hi))
    return float(
        np.hypot((np.hypot(d[:, 0], d[:, 1]) - r).clip(0), (d[:, 2] - HALF_THICKNESS).clip(0)).min()
    )


def mount_audit(parts, envelopes):
    """Check occupied spaces of the aft assembly against the pod and other
    structures. Assigned boom/saddle joints are deliberate interfaces.
    For a saddle that overhangs its supporting tube, flag the attachment."""
    key = hull_key(parts)
    bounds = {t["name"]: limitbox(t) for t in parts}
    candidates = []
    for t in sorted(parts, key=lambda p: p["name"] != "Rear_Motor_Clamp"):
        if not rear_member(t) or t["group"] == "prop":
            continue
        name = t["name"]
        if name.endswith("_Bridge_Saddle"):
            boom = bounds[name.split("_")[0] + "_Tail_Boom"]
            a, b = bounds[name]
            if a[0] < boom[0][0] or b[0] > boom[1][0]:
                candidates.append((0.0, name, "Boom_end"))
        for u in parts:
            label = u["name"]
            if rear_member(u) or u["group"] in ("prop", "motor"):
                continue
            if label.endswith("_Tail_Boom") and (
                name.endswith(("_Bridge_Saddle", "_Bridge_Fairing"))
                or name == "Rear_Lift_Crossbeam"
            ):
                continue
            if u["group"] == "hull":
                if candidates and box_sep(bounds[name], pod_bounds(key)) > min(candidates)[0]:
                    continue
                d = mount_to_pod(key, json.dumps(t, separators=(",", ":")))
            elif u["type"] == "loft":
                # The central root is much longer than outboard portions.
                lo, hi = aabb(u)
                a, b = bounds[name]
                d = float(np.linalg.norm(np.maximum(0, np.maximum(a - hi, lo - b)), axis=1).min())
            else:
                d = max(0.0, box_sep(bounds[name], envelopes.get(label, bounds[label])))
            candidates.append((d, name, label))
    if not candidates:
        raise ValueError("Missing rear mount")
    return min(candidates)


def rear_wing_bounds(parts, rear):
    """Subdivide local wing root strips before bounding them. A single
    station cap can include hundreds of mm of empty air in its bounding box.
    Subdividing the rendered station triangles preserves their coverage."""
    boxes = []
    for t in parts:
        if t["group"] != "wing":
            continue
        a = array(t["sections"])
        b = np.roll(a, -1, axis=1)
        faces = [
            np.stack(v, axis=-2).reshape((-1, 3, 3))
            for v in ((a[:-1], b[:-1], b[1:]), (a[:-1], b[1:], a[1:]))
        ]
        for ring in (a[0], a[-1]):
            faces.append(
                np.stack(
                    (
                        ring,
                        np.roll(ring, -1, axis=0),
                        np.broadcast_to(ring.mean(axis=0), ring.shape),
                    ),
                    axis=1,
                )
            )
        mesh = np.concatenate(faces)
        lo, hi = mesh.min(axis=1), mesh.max(axis=1)
        rel = np.maximum(0, np.maximum(lo - rear, rear - hi))
        boxes.append((t["name"], mesh, rel))
    return boxes


def rear_wing_gap(boxes, radius, center):
    def gap(q):
        return np.hypot(
            (np.linalg.norm(q[..., :2], axis=-1) - radius).clip(0),
            (abs(q[..., 2]) - HALF_THICKNESS).clip(0),
        )

    closest = []
    for name, tri, rel in boxes:
        lb = gap(rel)
        best = math.inf
        for step in range(13):
            bound = float(lb.min())
            if best - bound < 0.05 or step == 12 or len(lb) > 100_000:
                break
            active = tri[lb <= min(bound + 2.0, best)]
            if not len(active):
                break
            # Subdivide only those boxes capable of improving the upper bound.
            # The retained minimum vertex distance covers all pruned boxes.
            best = min(best, float(gap(active - center).min()))
            if best - bound < 0.05:
                break
            active = tri[lb < best]
            if not len(active):
                break
            a, b, c = active.transpose(1, 0, 2)
            ab = (a + b) * 0.5
            bc = (b + c) * 0.5
            ac = (a + c) * 0.5
            tri = np.concatenate(
                [np.stack(v, axis=1) for v in ((a, ab, ac), (ab, b, bc), (ac, bc, c), (ab, bc, ac))]
            )
            lb = gap(np.maximum(0, np.maximum(tri.min(axis=1) - center, center - tri.max(axis=1))))
        closest.append((min(bound, best), "Rear", name, None))
    return min(closest)


def disk_audit(
    parts, p, control_envelopes, allowance=8.0, ground=-268.0, offset=110.0, pairs=False
):
    front = [
        t
        for t in parts
        if t["group"] == "pivot" and t["type"] == "tube" and t["name"].endswith("_Tilt_Pivot")
    ]
    if len(front) != 2:
        raise ValueError("Expected two tilt pivots")
    angles = np.linspace(0, 90, 181)
    rear = array([p["rearX"], 0, p["rearZ"]])
    pivots = [((array(t["a"]) + array(t["b"])) / 2) for t in front]
    key = hull_key(parts)
    inp = []
    for t in parts:
        if t["group"] in ("prop", "motor", "rear"):
            continue
        if t["group"] in ("wing", "hull"):
            rings = array(t["sections"])
            n = rings.shape[1]
            for a in range(0, n, 4):
                indices = np.arange(a, min(a + 4, n) + 1) % n
                strip = rings[:, indices, :]
                lows, highs = strip.min(axis=1), strip.max(axis=1)
                inp.extend(
                    (t["name"], l, h)
                    for l, h in zip(
                        np.minimum(lows[:-1], lows[1:]), np.maximum(highs[:-1], highs[1:])
                    )
                )
            for ring in rings[[0, -1]]:
                inp.append((t["name"], ring.min(axis=0), ring.max(axis=0)))
            continue
        if t["name"] in control_envelopes:
            ll, hh = control_envelopes[t["name"]]
            lo, hi = ll[None, :], hh[None, :]
        else:
            lo, hi = aabb(t)
        inp.extend((t["name"], l, h) for l, h in zip(lo, hi))
    names = [n for n, _, _ in inp]
    boxes = (array([l for _, l, _ in inp]), array([h for _, _, h in inp]))
    front_marg = [disk_gaps(boxes, k, offset, angles) for k in pivots]
    rear_marg = disk_gaps(boxes, rear, 0, [90.0])
    hull = next(t["name"] for t in parts if t["group"] == "hull")
    # Aft pod uses the separate conservative station envelopes.
    wing_bounds = rear_wing_bounds(parts, rear)
    rear_marg[0][:, np.isin(names, [hull] + [w[0] for w in wing_bounds])] = np.inf
    out = []

    def measure(dists, who, error, r):
        axial, rad = dists
        gap = np.hypot((axial - HALF_THICKNESS).clip(0), (rad - r).clip(0))
        i, j = np.unravel_index(gap.argmin(), gap.shape)
        return (
            max(0.0, float(gap[i, j] - error)),
            who,
            names[j],
            float(angles[i]) if who != "Rear" else None,
        )

    rear_cache = {}
    for inch in range(7, 13):
        r = math.hypot(12.7 * inch, FRONT_HALF_CHORD)
        front_bounds = []
        eps = (
            2
            * math.hypot(offset + HALF_THICKNESS, r)
            * math.sin(math.radians(angles[1] - angles[0]) / 4)
        )
        front_ground = math.inf
        for pv, marg in zip(pivots, front_marg):
            side = "Port" if pv[1] < 0 else "Starboard"
            front_bounds.append(measure(marg, side, eps, r))
            gap = pv[2] - r - ground
            front_ground = min(front_ground, gap)
            front_bounds.append((gap, side, "Ground", 0.0))
        # Opposite front drive hardware stays inside its disk's lateral
        # projection throughout tilt. This remains valid for unequal tilts.
        front_bounds.append(
            (abs(pivots[1][1] - pivots[0][1]) - 2 * r, "Port", "Starboard_disk", 0.0)
        )
        for back in range(7, 13) if pairs else [p.get("rearProp") or inch]:
            rr = math.hypot(12.7 * back, REAR_HALF_CHORD)
            if back not in rear_cache:
                dg = disk_to_pod(key, p["rearX"], p["rearZ"], back)
                rear_cache[back] = [
                    measure(rear_marg, "Rear", 0.0, rr),
                    (dg, "Rear", hull, None),
                    (rear[2] - HALF_THICKNESS - ground, "Rear", "Ground", None),
                    rear_wing_gap(wing_bounds, rr, rear),
                ]
            rear_bounds = rear_cache[back]
            # A front disk reaches its aftmost x in hover. Rear motor and
            # front drives fit within the corresponding x bounds as well.
            cross = [
                (rear[0] - r - rr - pv[0], "Port" if pv[1] < 0 else "Starboard", "Rear_disk", 90.0)
                for pv in pivots
            ]
            fm = min(front_bounds + cross, key=lambda a: a[0])
            rm = min(rear_bounds + cross, key=lambda a: a[0])
            gap, who, nm, at = min(front_bounds + rear_bounds + cross, key=lambda a: a[0])
            out.append(
                dict(
                    inch=inch,
                    rear_inch=back,
                    mm=mm(gap),
                    part=nm,
                    angle=at,
                    rotor=who,
                    front_mm=mm(fm[0]),
                    front_part=fm[2],
                    front_angle=fm[3],
                    rear_mm=mm(rm[0]),
                    rear_part=rm[2],
                    rear_pod_mm=mm(rear_bounds[1][0]),
                    status="PASS" if gap >= allowance else "HOLD",
                    ground_mm=mm(min(front_ground, rear_bounds[2][0])),
                    angular_guard_mm=mm(eps),
                    envelope_width_mm=mm(
                        max(t[1] for t in pivots) - min(t[1] for t in pivots) + 2 * r
                    ),
                )
            )
    return out


def shifted(model, dx):
    """Shift each affected point without changing any other design variable."""
    m = copy.deepcopy(model)
    m["p"]["rearX"] += dx
    for t in m["parts"]:
        if rear_member(t):
            for attr in ("a", "b", "c"):
                if attr in t:
                    t[attr][0] += dx
    return m


def propose_shift(model, flags):
    """Propose only the first 5 mm increment passing the *full* rescreen.
    This is a bounded static fit search. It never silently edits the parent."""
    x = model["p"]["rearX"]

    def answer(status, dx, reason):
        return dict(status=status, shift_mm=dx, rearX=x + dx, reason=reason)

    if not flags:
        return answer("NONE", 0, "No repair required")
    if any(f not in ("Disk envelope", "Rear assembly clearance") for f in flags):
        return answer("HOLD", 0, "Non-propulsion constraints remain")
    key = hull_key(model["parts"])
    _, back = prop_pair(model["p"])
    clamp = next(t for t in model["parts"] if t["name"] == "Rear_Motor_Clamp")
    for dx in range(5, 36, 5):
        if x + dx > 625:
            break
        moved = copy.deepcopy(clamp)
        moved["c"][0] += dx
        if mount_to_pod(key, json.dumps(moved, separators=(",", ":"))) < MOUNT_ALLOWANCE:
            continue
        if disk_to_pod(key, x + dx, model["p"]["rearZ"], back) < 8.0:
            continue
        checked = audit(shifted(model, dx), plan=False)
        if checked["status"] == "PASS":
            return answer(
                "PROPOSED", dx, "Entire rear assembly translated. Geometric recheck passed."
            )
    return answer("HOLD", 0, "No passing 5 mm increment within 35 mm aft")


def orientation(t):
    return Rotation.from_euler("XYZ", t.get("rotation", [0, 0, 0])).as_matrix()


def control_audit(model):
    """SAT lower bounds along panel axes, plus independently moving rudders.

    The separation of any two OBBs along any axis is a lower bound on
    their clearance. Positive results after the guard exclude contact
    between sampled orientations as well as between samples.
    """
    parts = model["parts"]
    hinges = model.get("hinges", {})
    ang = np.linspace(-20.0, 20.0, 81)
    moving = []
    envelopes = {}
    gaps = []
    for part in parts:
        name = part["name"]
        if part["group"] not in ("elevator", "rudder") or name not in hinges:
            continue
        hinge = hinges[name]
        origin = array(hinge["point"])
        axis = array(hinge["axis"])
        axis /= np.linalg.norm(axis)
        center = array(part["c"]) - origin
        ext = array(part["size"]) / 2.0
        rot = Rotation.from_rotvec(np.radians(ang)[:, None] * axis).as_matrix()
        cc = origin + rot @ center
        q = rot @ orientation(part)
        hx = abs(q) @ ext
        # Conservative lever arm ignores the axis-parallel component.
        typ = orientation(part)
        radius = np.linalg.norm(center - axis * (center @ axis)) + np.sum(
            np.linalg.norm(np.cross(typ.T, axis), axis=1) * ext
        )
        guard = 2 * radius * math.sin(math.radians(ang[1] - ang[0]) / 4)
        envelope = ((cc - hx).min(axis=0) - guard, (cc + hx).max(axis=0) + guard)
        envelopes[name] = envelope
        moving.append((name, cc, q, ext, hx, guard))

    for i, (name, cc, q, ext, hx, guard) in enumerate(moving):
        for part in parts:
            nm = part["name"]
            if part["group"] == "prop" or nm in envelopes:
                continue
            fixed = limitbox(part)
            if box_sep(envelopes[name], fixed) > 30:
                continue
            if part["type"] == "box":
                b = array(part["c"])
                boxrot = orientation(part)
                hb = array(part["size"]) / 2.0
            else:
                b = (fixed[1] + fixed[0]) / 2
                boxrot = np.eye(3)
                hb = (fixed[1] - fixed[0]) / 2
            # Face normals from each box. Edge axes would only improve bound.
            dif = cc - b
            along = abs(q.transpose(0, 2, 1) @ boxrot)
            g1 = abs(np.einsum("ni,nij->nj", dif, q)) - ext - along @ hb
            g2 = abs(dif @ boxrot) - hb - along.transpose(0, 2, 1) @ ext
            sep = np.maximum(g1.max(axis=1), g2.max(axis=1)) - guard
            j = int(np.argmin(sep))
            gaps.append((float(sep[j]), name, nm, float(ang[j]), None))
        for nm, cc2, _, _, hx2, g in moving[i + 1 :]:
            # All independent rudder / elevator angle pairs.
            sep = (abs(cc[:, None] - cc2) - hx[:, None] - hx2).max(axis=-1) - guard - g
            ix, iy = np.unravel_index(sep.argmin(), sep.shape)
            gaps.append((float(sep[ix, iy]), name, nm, float(ang[ix]), float(ang[iy])))
    return gaps, envelopes


def audit(model, plan=True):
    """Run static, packaging and rigid-body clearance screens for one model."""
    parts = model["parts"]
    p = model["p"]
    flags = []
    wings = [t for t in parts if t["group"] == "wing" and t["type"] == "loft"]
    spars = [t for t in parts if t["group"] == "spar" and t["type"] == "tube"]
    cf = [t for t in parts if t["group"] in ("spar", "boom", "arm") and t["type"] == "tube"]
    span = max(limitbox(w)[1][1] for w in wings) - min(limitbox(w)[0][1] for w in wings)
    if span > 1800.0001:
        flags.append("Span over 1800 mm")
    if abs(span - p["span"]) > 0.1:
        flags.append("Declared and measured span differ")
    if len(spars) != 2:
        flags.append("Expected two straight spars")
    if len(cf) < 4:
        flags.append("CF members missing")
    pairs = []
    for i, t in enumerate(cf):
        if not 0 <= t.get("ri", 0) < t["r"]:
            flags.append("Tube radii " + t["name"])
        for other in cf[i + 1 :]:
            if "Rear_Lift_Crossbeam" in (t["name"], other["name"]):
                # The crossbeam is flat-ended and terminates inside two saddles.
                # Its box gap to each perpendicular tube equals the lateral gap
                # when centers share an elevation and their x extents overlap.
                d = box_sep(limitbox(t), limitbox(other))
            else:
                d = segment_separation(t["a"], t["b"], other["a"], other["b"]) - t["r"] - other["r"]
            pairs.append((d, t["name"], other["name"]))
    stock = min(pairs) if pairs else (None, None, None)
    if stock[0] is None or stock[0] < 0.5:
        flags.append("CF member clearance")
    spar = spar_audit(spars, wings)
    if spar[0] is None or spar[0] < 0.8:
        flags.append("Spar cover below 0.8 mm")
    fit, path, ppairs = inner_audit(parts)
    empty = (None, None, None)
    pack = min(fit, default=empty)
    access = min(path, default=empty)
    inter = min(ppairs, default=empty)
    if pack[0] is None or pack[0] < 0.5:
        flags.append("Payload cavity")
    if inter[0] is None or inter[0] < 0.5:
        flags.append("Payload separation")
    if access[0] is None or access[0] < 0.5:
        flags.append("Vertical removal path")
    gaps, envelopes = control_audit(model)
    controls = min(gaps, key=lambda x: x[0], default=(None,) * 5)
    if len(envelopes) != 3:
        flags.append("Control hinge definition")
    if controls[0] is None or controls[0] <= 0:
        flags.append("Control sweep")
    inch, back = prop_pair(p)
    mount = mount_audit(parts, envelopes)
    if mount[0] < MOUNT_ALLOWANCE:
        flags.append("Rear assembly clearance")
    pairs_all = disk_audit(parts, p, envelopes, pairs=True)
    disks = [row for row in pairs_all if row["rear_inch"] == (p.get("rearProp") or row["inch"])]
    selected = next(row for row in disks if row["inch"] == inch and row["rear_inch"] == back)
    if selected is None or selected["status"] != "PASS":
        flags.append("Disk envelope")
    return dict(
        id=model["id"],
        status="HOLD" if flags else "PASS",
        flags=flags,
        span_mm=mm(span),
        cf_mm=mm(stock[0]),
        cf_pair=stock[1:],
        spar_mm=mm(spar[0]),
        spar_part=spar[1],
        spar_station_mm=mm(spar[2]),
        payload_mm=mm(pack[0]),
        payload_part=pack[1],
        payload_station_mm=mm(pack[2]),
        access_mm=mm(access[0]),
        access_pair=access[1:],
        payload_pair_mm=mm(inter[0]),
        payload_pair=inter[1:],
        control_mm=mm(controls[0]),
        control_pair=controls[1:3],
        control_angles=controls[3:],
        disks=disks,
        disk_pairs=pairs_all,
        selected_disk=selected,
        mount_mm=mm(mount[0]),
        mount_part=mount[1],
        mount_pair=mount[1:],
        repair=propose_shift(model, flags) if plan else None,
        limits=dict(
            disk_allowance_mm=8,
            mount_allowance_mm=MOUNT_ALLOWANCE,
            bore_radial_mm=BORE,
            blade_thickness_mm=5,
            tilt_deg=[0, 90, 0.5],
            controls_deg=[-20, 20, 0.5],
            cf_gap_mm=0.5,
            payload_gap_mm=0.5,
            spar_cover_mm=0.8,
            ground_z_mm=-268,
        ),
        scope="Rigid geometric screen. Spar cover and payload access include the bore. Sampled screens with conservative aft pod station boxes. Control and prop sweeps include angular guards. Assumes level skids and assigned drive interfaces. Check wiring, joints, tray withdrawal, flex and loaded motion separately.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    result = audit(json.loads(args.model.read_text()))
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["id"], result["status"], result["flags"])
