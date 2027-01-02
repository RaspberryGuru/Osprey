"""Per-attempt evidence. A missing label is different from a failed mesh."""

import time, json, re
from feasibility import forecast
import pop517 as pop


def save(path, obj):
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(obj, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def command_failure(command, code, text):
    # Ignore secondary failures while translating the OpenFOAM stack.
    clean = [s.strip() for s in text.splitlines() if s.strip() and "addr2line" not in s]
    first = next(
        (
            i
            for i, s in enumerate(clean)
            if re.search(
                r"FOAM FATAL|Floating point exception|Segmentation fault|SIG(FPE|SEGV|ABRT)|^\*\*\*",
                s,
                re.I,
            )
        ),
        None,
    )
    focus = clean[first : first + 14] if first is not None else clean[-14:]
    return dict(
        command=command,
        returncode=code,
        missing_symbols="addr2line" in text,
        first_error="\n".join(focus)[:1500] or "No primary diagnostic emitted",
        tail="\n".join(clean[-8:])[:1000],
    )


def quality(text):
    return [
        s.strip()[:320]
        for s in text.splitlines()
        if re.search(
            r"\*\*\*|Failed \d+ mesh checks|Writing .* to set|determinant \(wellposedness\)|Max skewness|non-orthogonality Max|Min volume|Number of regions:",
            s,
            re.I,
        )
    ][:35]


def start(folder, row):
    p = row["p"]
    return dict(
        schema=1,
        id=row["id"],
        key=row["key"],
        origin=row.get("origin"),
        role=row.get("role"),
        parents=row.get("parents", []),
        repair=row.get("repair"),
        parameters=p,
        predictions=dict(
            geometry=forecast(p),
            aero=pop.heuristic(p),
            **{k: row.get(k) for k in ("priority", "pred", "early_pred", "uncertainty", "rare")},
        ),
        stage="geometry",
        geometry_ok=None,
        mesh_ok=None,
        usable=None,
        started=time.time(),
    )


def finish(folder, event, reason="", fault=False):
    event.update(seconds=round(time.time() - event["started"], 3), reason=reason)
    event["outcome"] = "fault" if fault else "rejected" if reason else "accepted"
    if not fault:
        event["usable"] = not reason
        if event["stage"] == "geometry":
            event["geometry_ok"] = False
        if event["stage"] in ("volume", "disk_mesh"):
            event["mesh_ok"] = False
    for name in ("failure", "relocation-base", "relocation-disk", "rebalance", "mesh"):
        path = folder / (name + ".json")
        if path.is_file():
            event[name] = json.loads(path.read_text())
    path = folder / "screen.json"
    if path.is_file():
        obj = json.loads(path.read_text())
        event["clearance"] = {
            k: obj.get(k)
            for k in (
                "flags",
                "spar_mm",
                "control_mm",
                "control_pair",
                "payload_mm",
                "mount_mm",
                "selected_disk",
            )
        }
    for path in sorted(folder.glob("*.log")):
        if path.stem.startswith(("extended", "check")):
            event[path.stem] = quality(path.read_text(errors="replace"))
    return event
