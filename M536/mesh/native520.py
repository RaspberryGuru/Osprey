"""Write the volume force field shared by the native lane and FP64 reference."""

import os
from pathlib import Path

import numpy as np
import solver517 as fields


def install_source(case, accel):
    """Prescribe the disk acceleration in mesh order, in m/s², without dynamic code."""
    case = Path(case)
    path = case / "constant" / "diskAcceleration"
    if any(
        os.path.lexists(case / p) for p in ("constant/fvOptions", "system/fvOptions", "dynamicCode")
    ):
        raise ValueError("A clean case without other sources is required")
    a = np.ascontiguousarray(accel, dtype="<f8")
    if a.ndim != 2 or a.shape[1] != 3 or len(a) >= 2**31 or not np.isfinite(a).all():
        raise ValueError("Expected a finite cell-by-component acceleration field")
    loaded = int(np.count_nonzero(np.any(a != 0, axis=1)))
    if not loaded:
        raise ValueError("The powered case requires a loaded disk")
    header = f"""FoamFile
{{
    version 2.0;
    format binary;
    arch "LSB;label=32;scalar=64";
    class volVectorField;
    location "constant";
    object diskAcceleration;
}}
dimensions [0 1 -2 0 0 0 0];
internalField nonuniform List<vector>
{len(a)}
("""
    end = b""")
;
boundaryField
{
    mid { type symmetry; }
    far { type zeroGradient; }
    outlet { type zeroGradient; }
    body { type zeroGradient; }
}
"""
    with path.open("xb") as handle:
        handle.write(header.encode("ascii"))
        handle.write(memoryview(a).cast("B"))
        handle.write(end)
    if not np.array_equal(fields._array(path, "<f8", 3, field=True)[0], a):
        raise IOError("Disk field round-trip failed")
    return dict(cells=len(a), loaded=loaded, sha256=fields._hash(path), source="diskAcceleration")
