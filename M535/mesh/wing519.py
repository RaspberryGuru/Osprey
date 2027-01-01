"""Stratified wing proposals in mm and degrees. This module only generates geometry.

For the first three lanes, choose span, chord and section together. Their
span, root chord and profile sets are disjoint, so downstream proxy ranking
cannot turn all three into the same wing. The fourth lane varies the section
independently of those sets. The fifth explores stronger washout and sweep.
"""

from math import radians, cos

FAMILIES = ("short-wing", "mid-wing", "long-wing", "airfoil", "wing-shape")
_BANDS = {
    "short-wing": (1300, 1460, 301, 320, 0.81, 0.92, ("4415", "4412")),
    "mid-wing": (1470, 1630, 277, 300, 0.76, 0.91, ("2415", "2412")),
    "long-wing": (1650, 1800, 240, 276, 0.72, 0.89, ("G4",)),
    "airfoil": (1490, 1800, 265, 316, 0.74, 0.91, ("0012", "2412", "4412", "2415", "4415")),
    "wing-shape": (1450, 1800, 265, 308, 0.77, 0.91, ("G4", "4415", "2415")),
}
_OFFSET = dict(G4=1.95)
_OFFSET.update({"4412": 2.35, "4415": 2.35, "2412": 1.20, "2415": 1.20, "0012": 0.0})


def _gain(span, chord, taper, sweep):
    # Projected area times finite-wing lift slope, ignoring constant factors.
    area = span * chord * (1 + taper) * 0.5e-6
    aspect = (span * 0.001) ** 2 / area
    return area * cos(radians(sweep)) / (1 + 2 / (0.82 * aspect))


def wing(family, base, rng, i):
    """Return only the changed parameter block. Both input dictionaries and solver settings stay untouched."""
    lo, hi, cmin, cmax, tmin, tmax, sections = _BANDS[family]
    span = lo + 5 * ((int(i) * 13) % ((hi - lo) // 5 + 1))
    foil = sections[int(i) % len(sections)]
    taper = round(0.005 * rng.randint(round(200 * tmin), round(200 * tmax)), 3)
    # Balance projected area against span. Low aspect ratio and symmetric
    # sections need extra chord near the 15 m/s operating point.
    nominal = 0.400 + 0.046 * (1800 - span) / 500 + (0.038 if foil == "0012" else 0)
    guess = 2e6 * nominal / (span * (1 + taper))
    center = max(cmin, min(cmax, guess))
    chord = round(rng.triangular(cmin, cmax, center)) if i % 4 else rng.randint(cmin, cmax)
    extreme = family == "wing-shape"
    sweep = (
        round(0.1 * rng.choice((-1, 1)) * rng.randint(10, 25), 1)
        if extreme
        else round(rng.randint(-6, 10) / 10, 1)
    )
    dihedral = rng.randint(0, 6 if extreme else 3) / 20
    twist = rng.randint(40, 60) / 20 if extreme else rng.randint(7, 34) / 20
    # Approximate lift target of 4.1 kg at 15 m/s in 1.204 kg/m³ air.
    # Invert the finite-wing slope in _gain. This is a proposal proxy only.
    ref = 4.1 * 9.80665 / (0.5 * 1.204 * 15**2) / (2 * 3.141592653589793) * 180 / 3.141592653589793
    alpha = ref / _gain(span, chord, taper, sweep)
    incidence = alpha - rng.uniform(0.45, 1.60) - _OFFSET[foil] + 0.45 * twist
    incidence = max(4.5, min(7.25, round(20 * incidence) / 20))
    result = dict(
        span=span,
        chord=chord,
        taper=taper,
        foil=foil,
        sweep=sweep,
        dihedral=dihedral,
        inc=incidence,
        twist=twist,
    )
    if extreme:
        result.update(
            tip=rng.choice((rng.randint(10, 30), rng.randint(50, 65))),
            tipCamber=rng.randint(72, 122) / 100 if foil == "G4" else 1.0,
        )
    elif foil != "G4" and base.get("tipCamber", 1.0) != 1.0:
        result["tipCamber"] = 1.0
    return result
