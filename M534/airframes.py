"""Smooth volume deformations of the fixed G025 half mesh, in metres."""

import hashlib
import math
import re
import numpy as np

ALPHA = 0.8912093951908975
ELEVATOR = 1.2745661374224084
THRUST = 4.392529686738976
WEIGHT = 4.104777804501719 * 9.80665
CG_Z = -0.09519688558318269
HINGE = np.array([0.8283334444807061, 0.0, -0.0793350626803209])
# nose half-width multiplier increment, aft height increment, tip twist in degrees
PARENTS = {"nose": (-0.065, 0.0, 0.0), "aft": (0.0, -0.075, 0.0), "tip": (0.0, 0.0, -0.8)}


def roster():
    a, b, c = PARENTS.values()
    return {**PARENTS, "cross": (a[0], b[1], c[2]), "reverse": (-a[0], b[1] / 2, -c[2])}


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3.0 - 2.0 * t)


def rotate(x, z, theta):
    c, s = np.cos(theta), np.sin(theta)
    return x * c + z * s, z * c - x * s


def deform(xyz, genes, delta):
    nose, aft, twist = genes
    if (
        not np.isfinite([*genes, delta]).all()
        or abs(nose) > 0.08
        or abs(aft) > 0.09
        or abs(twist) > 1
        or abs(delta) > 5
    ):
        raise ValueError("Outside deformation envelope")
    out = xyz.copy()
    x, y, z = xyz.T
    # Keep the propeller disks, far field and symmetry plane fixed.
    rad = smooth((0.17 - y) / 0.08) * smooth((0.22 - abs(z + 0.11)) / 0.11)
    out[:, 1] += nose * y * rad * smooth((-x - 0.13) / 0.20) * smooth((x + 0.70) / 0.15)
    out[:, 2] += aft * (z + 0.11) * rad * smooth((x - 0.175) / 0.14) * smooth((0.49 - x) / 0.14)
    angle = np.deg2rad(twist) * smooth((y - 0.56) / 0.32) * smooth((1.11 - y) / 0.18)
    angle *= smooth((0.33 - abs(x - 0.13)) / 0.17) * smooth((0.22 - abs(z + 0.04)) / 0.14)
    xx, zz = rotate(x - 0.13, z + 0.04, angle)
    out[:, 0] += xx - (x - 0.13)
    out[:, 2] += zz - (z + 0.04)
    # Apply an incremental deflection to the already-trimmed mesh.
    dx = x - HINGE[0]
    dz = z - HINGE[2]
    weight = smooth((dx + 0.003) / 0.007) * smooth((0.095 - dx) / 0.045)
    weight *= smooth((0.346 - y) / 0.014) * smooth((0.066 - abs(dz)) / 0.052)
    xx, zz = rotate(dx, dz, np.deg2rad(delta - ELEVATOR) * weight)
    out[:, 0] += xx - dx
    out[:, 2] += zz - dz
    return out


class Template:
    def __init__(self, root):
        self.root = root
        self.points = root / "case/constant/polyMesh/points"
        self.u = root / "case/0/U"
        self.original = self.u.read_text()
        raw = self.points.read_bytes()
        marker = re.search(rb"\n(\d+)\n\(", raw)
        self.xyz = np.frombuffer(raw, "<f8", int(marker[1]) * 3, marker.end()).reshape(-1, 3)
        self.head, self.tail = raw[: marker.end()], raw[marker.end() + self.xyz.nbytes :]
        if self.tail[:1] != b")":
            raise ValueError("Bad binary points")

    def write(self, genes, alpha, delta):
        if not -2 <= alpha <= 4:
            raise ValueError("Outside incidence envelope")
        pts = deform(self.xyz, genes, delta)
        dist = np.linalg.norm(pts - self.xyz, axis=1)
        if not np.isfinite(dist).all() or dist.max() > 0.016:
            raise ValueError("Invalid mesh movement")
        self.points.write_bytes(self.head + pts.tobytes() + self.tail)
        a = math.radians(alpha)
        v = f"({15 * math.cos(a):.16g} 0 {15 * math.sin(a):.16g})"
        u, count = re.subn(r"(?<=uniform )\([^()]*\)", v, self.original)
        if count != 2:
            raise ValueError("Bad inlet")
        self.u.write_text(u)
        return dict(
            point_hash=hashlib.sha256(pts).hexdigest(),
            moved=int((dist > 1.0e-9).sum()),
            max_mm=float(1000 * dist.max()),
        )
