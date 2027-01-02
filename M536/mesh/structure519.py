"""Twelve M5.19 geometry recipes. All positions and dimensions in mm, angles in degrees.

Pass an existing parameter record. Always normalize the returned updates and
apply the complete spar, clearance and mesh checks before simulating a child.
"""

import math

GROUPS = (
    ("outboard-tubes", "continuous-boom", "offset-pivots"),
    ("tail-arm", "raised-stabilizer", "rudder-aspect"),
    ("nose-sections", "pod-taper", "root-saddle"),
    ("nacelle-junction", "rear-bridge", "boom-fairings"),
)
FAMILIES = sum(GROUPS, ())


def structure(family, base, rng, i):
    """Return partial updates for sample i. Preserve the model's drive properties."""
    b = base

    def integer(lo, hi):
        return rng.randint(lo, hi)

    def step(lo, hi, d):
        return round(lo + d * integer(0, round((hi - lo) / d)), 5)

    def pair(j):
        v = list(b["v"])
        v[j : j + 2] = [step(-1, 1, 0.01), step(-1, 1, 0.01)]
        return v

    # The three mount architectures retain straight parallel carbon members.
    if family == "outboard-tubes":
        boom = integer(340, 410)
        return dict(
            arch="A",
            boom=boom,
            station=integer(boom + 65, 500),
            pivotX=integer(-160, -117),
            pivotZ=integer(-37, -26),
            fillet=step(0.90, 1.22, 0.01),
        )
    if family == "continuous-boom":
        boom = integer(340, 435)
        return dict(
            arch="B",
            boom=boom,
            station=boom,
            pivotX=integer(-160, -124),
            pivotZ=-78,
            boomFair=step(0, 0.95, 0.05),
        )
    if family == "offset-pivots":
        boom = integer(340, 435)
        return dict(
            arch="C", boom=boom, station=boom, pivotX=integer(-160, -116), pivotZ=integer(-46, -26)
        )

    # Keep the stabilizer connected to both fins and out of the rear disk.
    if family == "tail-arm":
        chord = integer(92, 125)
        x0 = max(750, math.ceil((b["rearX"] + 12.7 * b["rearProp"] + 0.5 * chord + 15) / 2) * 2)
        return dict(
            tailX=integer(x0 // 2, 450) * 2,
            tailChord=chord,
            elev=step(0.24, 0.34, 0.005),
            tailInc=step(0.5, 3.5, 0.05),
        )
    if family == "raised-stabilizer":
        return dict(
            tailZ=integer(-58, -24),
            tailInc=step(0.25, 4, 0.05),
            tailChord=integer(92, 120),
            elev=step(0.22, 0.33, 0.005),
        )
    if family == "rudder-aspect":
        return dict(
            fin=integer(120, 185),
            rudder=integer(26, 40),
            boom=integer(340, 425) if b["arch"] != "A" else b["boom"],
        )

    # The section control vector is copied so proposals cannot mutate the parent.
    if family == "nose-sections":
        return dict(nose=step(0.82, 1.23, 0.005), width=step(0.99, 1.065, 0.005), v=pair(0))
    if family == "pod-taper":
        return dict(
            after=step(0.85, 1.13, 0.005),
            shape=step(2.70, 3.40, 0.01),
            height=step(1, 1.065, 0.005),
            width=step(1, 1.065, 0.005),
        )
    if family == "root-saddle":
        return dict(
            blend=step(235, 329, 2), crown=step(0, 6, 0.5), wingZ=step(-63, -55, 0.5), v=pair(2)
        )

    if family == "nacelle-junction":
        return dict(
            nacelle=step(0.84, 1.14, 0.01), local=step(0, 4, 0.25), pivotX=integer(-160, -123)
        )
    if family == "rear-bridge":
        x0 = max(518, math.ceil(477 + 165 * (b["after"] - 1) + 36))
        x1 = min(570, math.floor(b["tailX"] - 0.5 * b["tailChord"] - 12.7 * b["rearProp"] - 15))
        return dict(
            rearX=integer(x0, max(x0, x1)),
            rearZ=integer(-36, -12),
            beamFair=step(0.65, 1.35, 0.01),
            v=pair(4),
        )
    if family == "boom-fairings":
        return dict(
            boomFair=0 if i % 5 == 0 else step(0.15, 0.95, 0.05),
            beamFair=step(0.65, 1.35, 0.01),
            v=pair(4),
            boom=integer(340, 435) if b["arch"] != "A" else b["boom"],
        )
    raise ValueError("unknown structure family " + str(family))
