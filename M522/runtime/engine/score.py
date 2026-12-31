"""M5.18.5 airframe scoring. Standard library only. See scoring.md for the assumptions."""
import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
if not (EVIDENCE / "comparison.csv").is_file():
    EVIDENCE = HERE.parent / "M5184" / "evidence"
RUBRIC = {
    "lift":      ("Lift capability", 25),
    "endurance": ("Endurance", 25),
    "authority": ("Actuator authority", 15),
    "gust":      ("Gust resilience", 15),
    "wind":      ("Wind endurance", 10),
    "stability": ("Static stability", 7),
    "print":     ("Manufacturability", 3),
}
LIMITS = {"cruise": .30, "routine": .60, "wind": .75, "recovery": .90}
ENERGY_WH = 216 * .90 * .80 - 2
MINIMUM = 60
POINTS = {
    "lift": ((.8, 0), (1., 60), (1.1, 80), (1.2, 100)),
    "endurance": ((0, 0), (57, 60), (87, 80), (117, 100)),
    "authority": ((.5, 100), (.75, 80), (1, 60), (1.5, 0)),
    "gust": ((0, 100), (.05, 80), (.10, 60), (.30, 0)),
    "wind": ((0, 0), (1., 60), (1.10, 80), (1.20, 100)),
    "stability": ((0, 100), (.5, 80), (1., 60), (1.5, 0)),
    "print": ((.50, 100), (.75, 80), (1., 60), (1.5, 0)),
}


def number(x, minimum=0):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < minimum:
        raise ValueError(f"Invalid measurement {x!r}")
    return x


def positive(x):
    if number(x) == 0:
        raise ValueError("Zero denominator")
    return x


def grade(key, measurement):
    """Interpolate and clamp one raw metric to 0..100."""
    points = POINTS[key]
    x = number(measurement)
    # A 57.0 min target can arrive as 56.99999999999999 after a Wh calculation.
    for anchor, exact in points:
        if math.isclose(x, anchor, rel_tol=0, abs_tol=1e-12):
            return exact
    if x <= points[0][0]:
        return points[0][1]
    for (a, y), (b, z) in zip(points, points[1:]):
        if x <= b:
            return y + (z-y) * (x-a)/(b-a)
    return points[-1][1]


def cruise_minutes(power_W, other_Wh, available_Wh=ENERGY_WH):
    """Deduct vertical, transition and excess turn energy first."""
    return 60 * max(0, number(available_Wh) - number(other_Wh)) / positive(power_W)


def route(speed_m_s, wind_m_s, angle_deg):
    """Equal opposing legs. Angle between wind vector and first ground leg."""
    v, w = positive(speed_m_s), number(wind_m_s)
    a = math.radians(number(angle_deg, -math.inf))
    if w >= v:
        return None  # no positive ground speed on both legs
    cross = w*math.sin(a)
    along = w*math.cos(a)
    base = math.sqrt(v*v - cross*cross)
    out, back = base + along, base - along
    harmonic = 2*out*back/(out+back)
    return dict(out_m_s=out, back_m_s=back, mean_m_s=harmonic, factor=v/harmonic)


def wind_grade(available_Wh, demand_Wh):
    """Energy for each complete closed route includes all flight phases. None means unreachable."""
    values = [0 if d is None else number(available_Wh) / positive(d) for d in demand_Wh]
    return grade("wind", min(values))


def utilization(travel, rate, torque, condition):
    """Each argument is the maximum absolute fraction over actuators and directions."""
    return max(map(number, (travel, rate, torque))) / LIMITS[condition]


def authority_grade(demands, achieved):
    """List of normalized concurrent demands. Missing evidence belongs in an open row."""
    if type(achieved) is not bool:
        raise ValueError("Required response is unknown")
    worst = max(map(number, demands))
    return grade("authority", worst) if achieved else 0


def gust_grade(events):
    """Each event supplies peak absolute vertical force error / weight, demand ratio, recovery."""
    return min(min(grade("gust", error), authority_grade([demand], recovered))
               for error, demand, recovered in events)


def stability_grade(deviations):
    """Distances from target restoring derivatives, divided by prescribed half-band widths."""
    return min(grade("stability", d) for d in deviations)


def layout_grade(reach, parts, reference_reach, reference_parts):
    """Provisional relative index for the wing layout alone."""
    return .85*grade("print", number(reach)/positive(reference_reach)) + \
           .15*grade("print", positive(parts)/positive(reference_parts))


def mark(key, value=None, kind="exact", note=""):
    """'exact' means complete input to the rubric, never absence of physical uncertainty."""
    if kind == "open":
        if value is not None:
            raise ValueError("Open grades carry no value")
    elif kind not in ("exact", "lower", "upper", "proxy") or number(value) > 100:
        raise ValueError("Invalid grade")
    label, weight = RUBRIC[key]
    return dict(id=key, label=label, weight=weight, grade=value, kind=kind, note=note)


def assess(case_id, grades, *, geometry, trim, numerics, panel, confidence):
    """Gate first. No renormalization and no credit for an unmeasured category."""
    if not panel or not confidence or any(x is not None and type(x) is not bool for x in (geometry, trim, numerics)):
        raise ValueError("Missing panel or malformed evidence")
    grades = [mark(r["id"], r["grade"], r["kind"], r["note"]) for r in grades]
    if sorted(r["id"] for r in grades) != sorted(RUBRIC):
        raise ValueError("Exactly one entry per category is required")
    if geometry is False:
        status = "rejected"
    elif numerics is False:
        status = "hold"
    elif trim is False:
        status = "untrimmed"
    elif None in (geometry, trim, numerics) or any(r["kind"] != "exact" for r in grades):
        status = "incomplete"
    else:
        status = "pass" if min(r["grade"] for r in grades) >= MINIMUM else "miss"
    complete = status in ("pass", "miss")
    floor = math.fsum(r["weight"] * max(0, MINIMUM-r["grade"]) / 100
                      for r in grades if r["kind"] in ("upper", "exact"))
    total = math.fsum(r["weight"] * r["grade"]/100 for r in grades) if complete else None
    if status not in ("pass", "miss", "incomplete"):
        floor = None
    return dict(id=case_id, panel=panel, grades=grades, status=status, confidence=confidence,
                geometry=geometry, trim=trim, numerics=numerics, total=total,
                shortfall=floor if complete else None, shortfall_floor=floor)


def rank(records):
    """Compare complete, like-for-like inputs only. Resolve numerical uncertainty separately."""
    if len({r["panel"] for r in records}) != 1 or any(r["status"] not in ("pass", "miss") for r in records):
        raise ValueError("A single comparable, complete panel is required")
    def key(r):
        return (r["status"] != "pass", r["shortfall"], -r["total"])
    ordered = sorted(records, key=key)
    result = []
    for i, r in enumerate(ordered):
        if not i or key(r) != key(ordered[i-1]):
            place = i + 1
        result.append(dict(r, rank=place))
    return result


def fixtures():
    """Deliberately synthetic, already normalized. Input-level tests live in test_score.py."""
    examples = [
        ("Surplus", [100, 40, 100, 100, 100, 100, 100], "Excellent marks elsewhere cannot offset a large endurance deficit."),
        ("Close", [80, 55, 80, 80, 80, 80, 80], "A smaller deficit takes priority among misses."),
        ("Minimum", [60]*7, "Every requirement just passes."),
        ("Balanced", [85, 85, 85, 85, 85, 85, 85], "Strong across all seven categories."),
        ("Tie A", [80, 70, 75, 75, 75, 75, 75], "More lift margin. Tied on weighted grade."),
        ("Tie B", [70, 80, 75, 75, 75, 75, 75], "More endurance. Tied on weighted grade."),
    ]
    records = []
    for case_id, values, note in examples:
        r = assess(case_id, [mark(k, v) for k, v in zip(RUBRIC, values)],
                   geometry=True, trim=True, numerics=True, panel="Synthetic", confidence="Synthetic")
        records.append(dict(r, note=note))
    return rank(records)


def print_screen(path):
    if not path.exists():
        return mark("print", kind="open", note="Wing layout data unavailable.")
    data = json.loads(path.read_text())
    actual = data["G025"]
    ref = data["A08-B"]
    reach, parts = actual["max_reach_mm"], actual["segments_per_side"]
    index = layout_grade(reach, parts, ref["max_reach_mm"], ref["segments_per_side"])
    return mark("print", index, "proxy",
                f"Wing only. {reach:.1f} mm reach, ≥{parts} span segments per side plus root splits. A08-B = 60.")


def check(value, expected):
    if not math.isclose(number(float(value), -math.inf), number(float(expected), -math.inf), rel_tol=1e-9, abs_tol=1e-10):
        raise ValueError(f"Evidence mismatch {value} vs {expected}")


def evaluate_row(row, source, layout):
    key = row["case"]
    spec = source["spec"]
    if (spec["name"] != key or spec["key"] != row["prop"] or
        row["direction"] != {-1: "standard", 1: "reversed"}[spec["spin"]] or
        row["mesh"] != ("refined_wake" if key.endswith("w2") else "primary")):
        raise ValueError("Wrong trim case")
    check(row["cells"], spec["cells"])
    check(row["body_alpha_deg"], spec["alpha"])
    check(row["TE_down_deg"], spec["delta"])
    check(row["speed_m_s"], 15)
    check(row["mass_kg"], source["weight"]/9.80665)
    check(row["avionics_W"], 10)
    check(row["compute_W"], 30)
    power = float(row["total_585_W"])
    check(power, float(row["drive_585_W"])+40)
    check(power, spec["power"]["m585"]["total"])
    minutes = cruise_minutes(power, 0)
    check(minutes, row["max_cruise_585_min"])
    errors = []
    for i, (mean, guard) in enumerate(zip(("support_minus_weight_N", "drag_minus_thrust_N", "net_My_Nm"),
                                         ("guard_L_N", "guard_D_N", "guard_My_Nm"))):
        check(row[mean], source["mean"][i])
        check(row[guard], source["guard"][i])
        errors.append((abs(float(row[mean])) + number(float(row[guard])))/positive(source["limits"][i]))
    balance = max(errors) <= 1.
    if balance != source["passes"] or row["trim_pass"] != str(balance):
        raise ValueError("Inconsistent trim status")
    trimmed = balance and spec["alpha"] <= 2
    wind = 30/3.6
    along, oblique, cross = [route(15, wind, d) for d in (0, 45, 90)]
    report = assess(key, [
        mark("lift", 60, "lower", "Nominal powered trim passed. Higher loads remain untested.")
        if trimmed else mark("lift", kind="open", note="Requires powered trim."),
        mark("endurance", grade("endurance", minutes), "upper",
             f"{minutes:.1f} min of straight cruise before VTOL, transition and turn costs."),
        mark("authority", kind="open", note="Need loaded travel, rate and torque across all axes."),
        mark("gust", kind="open", note="Need peak force, control demand and recovery under gusts."),
        mark("wind", kind="open", note="Wind kinematics only. Closed route and landing energy are open."),
        mark("stability", kind="open", note="Need signed restoring derivatives over the CG range."),
        layout,
    ], geometry=None, trim=trimmed, numerics=source["mesh"]["standard_ok"],
        panel="G025 / 15 m/s / 585 KV / "+row["mesh"], confidence="Limited")
    return dict(report, power_W=power, cruise_min=minutes,
                mesh=row["mesh"], extended_ok=source["mesh"]["extended_ok"],
                trim_limit_fraction=max(errors),
                wind=dict(out_back_factor=along["factor"], cross_factor=cross["factor"],
                          oblique_factor=oblique["factor"], ground_km=minutes*60*along["mean_m_s"]/1000))


def build(evidence=EVIDENCE, proxy=HERE/"make_proxy.json"):
    layout = print_screen(proxy)
    cases = {}
    with (evidence/"comparison.csv").open() as stream:
        for row in csv.DictReader(stream):
            case_id = row["case"]
            if case_id in cases:
                raise ValueError("Duplicate trim case")
            source = json.loads((evidence/(case_id+".json")).read_text())
            cases[case_id] = evaluate_row(row, source, layout)
    if set(cases) != {"s10c","r10c","s8c","r8c","s10cw2","r10cw2"}:
        raise ValueError("Expected six trim conditions")
    # One relative layout index per unique geometry, independent of propulsion.
    comparisons = {}
    if proxy.exists():
        measurements = json.loads(proxy.read_text())
        ref = measurements["A08-B"]
        for name, wing in measurements.items():
            comparisons[name] = layout_grade(wing["max_reach_mm"], wing["segments_per_side"],
                                             ref["max_reach_mm"], ref["segments_per_side"])
    return dict(cases=cases, examples=fixtures(), available_Wh=round(ENERGY_WH, 2), anchors=POINTS,
                layout_proxies=comparisons)


if __name__ == "__main__":
    data = build()
    (HERE/"scores.json").write_text(json.dumps(data, allow_nan=False, indent=2, ensure_ascii=False)+"\n")
    for name, row in data["cases"].items():
        print(f"{name:8} {row['power_W']:5.1f} W   cruise ≤ {row['cruise_min']:4.1f} min   "
              f"grade ≤ {row['grades'][1]['grade']:.2f}   deficit ≥ {row['shortfall_floor']:.2f}   {row['status']}")
