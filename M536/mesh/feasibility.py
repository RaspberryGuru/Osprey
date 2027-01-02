"""Deterministic geometric priors and bounded, auditable repairs in millimetres."""

import hashlib, json, math
import pop517 as pop


def fingerprint(p):
    # Integer and float spellings of a physical setting identify the same trial.
    def normalize(v):
        if isinstance(v, dict):
            return {k: normalize(t) for k, t in v.items()}
        if isinstance(v, list):
            return [normalize(t) for t in v]
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return v

    p = normalize(p)
    return hashlib.sha256(
        json.dumps(p, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def forecast(p):
    # Conservative projections only. No design is rejected on a proxy.
    flags = []
    dx = p["finX"] - p["camX"]
    aft = {"off": 36, "fair": 135}.get(p["duct"], p["outDX"] + 15)
    half = p["finL"] / 2 + 6
    free = max(dx - half - aft, -dx - half - 36) if p["fins"] else None
    if free is not None and free < 1:
        flags.append("vane_envelope")
    if p["duct"] == "scoop" and p["camX"] - 102 < -404:
        flags.append("scoop_shoulder")
    if p["duct"] in ("twin", "nose") and p["route"] != "arc":
        flags.append("duct_path")
    if p["duct"] in ("twin", "nose") and p["camX"] > -210:
        flags.append("payload_corridor")
    # The rudder starts ~71.5 mm aft of the tail reference. Lack of
    # axial clearance may still be acceptable when separated in span.
    tail_gap = 71.5 - (0.5 * p["tailChord"] * (1 + p["elev"]) + 3.5)
    if tail_gap < 0 and p["rudder"] >= 34:
        flags.append("tail_sweep")
    tip = p["chord"] * p["taper"] * {"0012": 0.12, "2415": 0.15, "4415": 0.15}.get(p["foil"], 0.12)
    if tip < 18:
        flags.append("thin_tip")
    return dict(
        version=1,
        flags=flags,
        risk="review" if flags else "ordinary",
        vane_margin_mm=free,
        tail_axial_mm=round(tail_gap, 3),
        tip_section_mm=round(tip, 3),
    )


def alternatives(row, reason, issues):
    """No parametric edits to manual requests, matched probes or fixed pod modules."""
    if row.get("origin") in ("manual", "refine") or row.get("role") == "refine":
        return
    p = row["p"]
    vane = "Vane " in reason or "Belly fins" in reason or "belly fins" in issues
    duct = "Duct " in reason or "passage" in reason
    sweep = "Control sweep" in reason
    if not (vane or duct or sweep):
        return
    if (vane or duct) and p["podShape"] != "legacy":
        return
    for level in (1, 2, 3):
        q = p.copy()
        if vane and p["fins"]:
            gap = math.ceil(p["finL"] / 2) + [0, 12, 30, 52][level]
            end = {"off": 36, "fair": 135}.get(p["duct"], p["outDX"] + 16)
            aft = p["camX"] + end + gap
            q["finX"] = aft if aft <= 310 else p["camX"] - gap - 42
            if not -355 <= q["finX"] <= 310 or abs(p["finX"] - q["finX"]) > 220:
                continue
        if duct and p["duct"] in ("nose", "twin", "scoop"):
            if p["duct"] == "scoop" and "overhang" in reason:
                q["camX"] = min(305, p["camX"] + 30 * level)
            elif p["duct"] != "scoop":
                q.update(route="arc")
            if level >= 2:
                q.update(
                    boreH=max(12, p["boreH"] - 2 * (level - 1)),
                    boreW=max(20, p["boreW"] - 3 * (level - 1)),
                    outW=max(18, p["outW"] - 2 * (level - 1)),
                )
                if p["duct"] != "scoop" and ("minGap" in reason or "breakthrough" in reason):
                    q["camX"] = max(-365, p["camX"] - 35 * (level - 1))
                    q["cam"] = max(0, p["cam"] - 4 * (level - 1))
        if sweep:
            # Preserve the full travel sweep, adjust planform dimensions instead.
            q.update(
                rudder=max(26, p["rudder"] - 3 * level),
                tailChord=max(85, p["tailChord"] - 4 * level),
            )
        q = pop.normalized(q)
        changes = {k: [p[k], v] for k, v in q.items() if v != p[k]}
        if not changes or row.get("guide") in changes:
            continue
        # Never transfer the parent's surrogate prediction to a modified design.
        out = {
            k: v
            for k, v in row.items()
            if k not in ("pred", "early_pred", "priority", "uncertainty", "rare", "mesh_forecast")
        }
        yield dict(
            out,
            p=q,
            key=fingerprint(q),
            id=row["id"] + "f" + str(level),
            heuristic=pop.heuristic(q),
            mesh_forecast=forecast(q),
            repair=dict(source=row["id"], source_key=row["key"], changes=changes, reason=reason),
        )
