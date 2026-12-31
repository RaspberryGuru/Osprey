#!/bin/sh
# Isolated OpenFOAM v1912 validation for the original powered G025 ten case.
# Requires postProcess on PATH and Python 3 with NumPy. Use trusted source fields.
# Usage: sh reference.sh /path/to/ten/case /path/to/ospreySimpleFoam NEW_OUTPUT_DIR
set -eu
test "$#" -eq 3 || { echo 'Expected source case, powered solver, and output directory.' >&2; exit 2; }
case "$1:$2:$3" in /*:/*:/*) ;; *) echo 'Use absolute paths.' >&2; exit 2;; esac
src=$1
solver=$2
dest=$3
test -x "$solver" && test -r "$src/240/phi" || exit 2
mkdir "$dest"
cd "$dest"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for name in case second; do
  mkdir "$name"
  for item in 0 240 system constant; do cp -rL "$src/$item" "$name/"; done
  (
    cd "$name"
    test "$name" = case && stamp=240 || stamp=245
    if [ "$name" = second ]; then
      sed -i 's/startTime 0;/startTime 240;/;s/endTime 240;/endTime 245;/;s/writeInterval 240;/writeInterval 5;/' system/controlDict
      "$solver" > ../second.log 2>&1
      test -f 245/phi
    fi
    grep -F 'div(phi,U) bounded Gauss upwind;' system/fvSchemes >/dev/null
    grep -F 'default cellLimited Gauss linear 1;' system/fvSchemes >/dev/null
    postProcess -time "$stamp" -funcs '(writeCellCentres writeCellVolumes grad(p) grad(U))' > "../grad$stamp.log" 2>&1

    # v1912's div function object takes one field. Construct individual oriented
    # face fluxes without reusing Blood's directed rows or its boundary suffix.
    # All patches are uncoupled. surfaceInterpolate supplies their exact velocity
    # values. Its linear internal values are deliberately discarded.
    cat > system/convDict <<'EOF'
FoamFile
{ version 2.0; format ascii; class dictionary; object convDict; }
functions {
 Uface
 {
  type surfaceInterpolate;
  libs ("libfieldFunctionObjects.so");
  fields ((U Uface));
 }
}
EOF
    postProcess -time "$stamp" -fields '(U phi)' -dict system/convDict > "../surface$stamp.log" 2>&1
    python3 - "$stamp" <<'PY'
import re
import sys
from pathlib import Path
import numpy as np

t = Path(sys.argv[1])
mesh = Path("constant/polyMesh")

def block(data, width=1, dtype="<f8", start=0):
    marker = re.compile(rb"\n(\d+)\n\(").search(data, start)
    if not marker:
        raise ValueError("Missing binary list")
    offset = marker.end()
    a = np.frombuffer(data, dtype, int(marker[1])*width, offset)
    if data[offset+a.nbytes:offset+a.nbytes+1] != b")":
        raise ValueError("Bad list dimensions")
    return (a if width == 1 else a.reshape(-1,width)), offset

def read(name, width=1):
    buf = (t/name).read_bytes()
    if b"LSB;label=32;scalar=64" not in buf[:1200]:
        raise ValueError(name)
    return block(buf, width)[0]

def surface_components():
    phi = (t/"phi").read_bytes()
    ph, p0 = block(phi)
    far, p1 = block(phi, start=p0+ph.nbytes)
    outlet, p2 = block(phi, start=p1+far.nbytes)
    if len(ph)!=1372465 or len(far)!=2016 or len(outlet)!=288:
        raise ValueError("Unexpected phi sizes")
    tail = phi[p2+outlet.nbytes:]
    if len(re.findall(rb"value\s+uniform\s+0;", tail)) != 2:
        raise ValueError("Expected zero mid and body flux")
    owner, neighbour = (block((mesh/name).read_bytes(),dtype="<i4")[0] for name in ("owner","neighbour"))
    U = read("U", 3)
    # Explicit upstream selection on undirected internal faces only.
    Uinternal = U[np.where(ph>0, owner[:len(ph)], neighbour)]
    Ub = (t/"Uface").read_bytes().split(b"boundaryField",1)[1]
    Ufar = np.fromstring(re.search(rb"far\s*\{[^}]*value\s+uniform\s*\(([^)]+)\)",Ub)[1].decode(),sep=" ")
    Uoutlet = block(Ub,3)[0]
    if Uoutlet.shape != (len(outlet),3) or Ufar.shape!=(3,):
        raise ValueError("Unexpected boundary velocity size")
    print(t, "far inflow, outflow, zero", (far<0).sum(), (far>0).sum(), (far==0).sum(),
          "outlet inflow", (outlet<0).sum(), "minimum", outlet.min(), flush=True)
    for j,key in enumerate(("momX","momY","momZ")):
        result = bytearray(phi)
        for ofs, values in [(p0,ph*Uinternal[:,j]),(p1,far*Ufar[j]),(p2,outlet*Uoutlet[:,j])]:
            result[ofs:ofs+values.nbytes] = values.astype("<f8").tobytes()
        result = re.sub(rb"object\s+phi;", b"object "+key.encode()+b";", result, count=1)
        result = result.replace(b"[0 3 -1 0 0 0 0]",b"[0 4 -2 0 0 0 0]",1)
        (t/key).write_bytes(result)

surface_components()
PY
    postProcess -time "$stamp" -funcs '(div(phi) div(momX) div(momY) div(momZ))' > "../div$stamp.log" 2>&1
    python3 - "$stamp" <<'PY'
import re
import sys
from pathlib import Path
import numpy as np

t = Path(sys.argv[1])
def vol(name, width=1):
    buf = (t/name).read_bytes()
    m = re.search(rb"\n446280\n\(",buf)
    if not m or b"LSB;label=32;scalar=64" not in buf[:1200]:
        raise ValueError(name)
    return np.frombuffer(buf, "<f8", 446280*width, m.end()).reshape(-1,width)

# boundedConvectionScheme::fvcDiv correction, evaluated from native div outputs.
divU = np.column_stack([vol("div(mom"+j+")") for j in "XYZ"]) - vol("div(phi)") * vol("U",3)
if not np.isfinite(divU).all():
    raise ValueError("Non-finite convection")
divU.astype("<f8").tofile("../div"+str(t)+".bin")
(divU*vol("V")).astype("<f8").tofile("../int"+str(t)+".bin")
for name, width in (("grad(U)",9),("grad(p)",3),("C",3),("V",1)):
    if not np.isfinite(vol(name, width)).all():
        raise ValueError(name)
print(t, "bounded convection per volume L2",np.linalg.norm(divU,axis=0))
PY
  )
done
