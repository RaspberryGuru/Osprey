"""Record once on the reference machine. Replay integer maps before PCG setup."""

import hashlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MAP = HERE / "parents.npz"


def identity(levels):
    h = hashlib.sha256()
    for j, l in enumerate(levels):
        for v in (l.owner, l.col, l.group if j + 1 < len(levels) else []):
            h.update(np.asarray([len(v)], "<i4").tobytes())
            h.update(np.asarray(v, "<i4").tobytes())
    return dict(digest=h.hexdigest(), sizes=[int(l.n) for l in levels])


def record(levels):
    fields = {
        str(i): np.diff(l.group, prepend=np.int32(0)).astype("<i4")
        for i, l in enumerate(levels[:-1])
    }
    np.savez_compressed(MAP, **fields)
    print(identity(levels))


def freeze(cpu):
    # Populate links exactly as _Grid.aggregate(), replacing only pr_match.
    from pressure import DIRECT

    if len(cpu.levels) != 1:
        raise ValueError("Expected a fresh pressure graph")
    with np.load(MAP, allow_pickle=False) as data:
        for index in range(len(data.files)):
            f = cpu.levels[-1]
            group = np.cumsum(data[str(index)], dtype=np.int32)
            if (
                f.n <= DIRECT
                or len(group) != f.n
                or group.min() != 0
                or group.max() >= f.n - 1
                or not np.bincount(group).all()
            ):
                raise ValueError("Invalid parent map")

            def match(name, off, col, w, target, lower):
                assert name == "pr_match"
                target[:] = group

            cpu.levels.append(f.aggregate(match))
    info = identity(cpu.levels)
    if (
        info["sizes"][-1] > DIRECT
        or info["digest"] != (HERE / "hierarchy.sha256").read_text().strip()
    ):
        raise ValueError("Pressure graph or parent map mismatch")
    return info


if __name__ == "__main__":
    import os
    import sys
    import tempfile

    sys.path.insert(0, str(HERE.parent / "M529"))
    from lanes import BASE, bench, bindings, solve

    library = Path(sys.argv[1]).resolve()
    os.chdir(BASE)
    with tempfile.TemporaryDirectory() as d:
        bench.unpack(Path(d))
        sim = solve.Simple(bindings.Library(library), Path(d))
        sim.step()
        record(sim.coupled.levels)
        (HERE / "hierarchy.sha256").write_text(identity(sim.coupled.levels)["digest"] + "\n")
