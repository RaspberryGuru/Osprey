"""Host ABI and build driver. Arithmetic lives in Blood. NumPy owns the flat buffers."""
import ctypes as ct
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import numpy as np

ROOT = Path(__file__).resolve().parent


class Library:
    def __init__(self, path):
        self.obj = ct.CDLL(str(Path(path).resolve()))
        if not hasattr(self.obj, 'osprey_float32_v1'):
            raise ValueError('Incompatible numerical library. Rebuild for this precision.')

    def call(self, symbol, *args):
        packed = []
        for x in args:
            if isinstance(x, np.ndarray):
                if (not x.flags.c_contiguous or x.ndim != 1 or not x.flags.aligned
                        or x.dtype not in (np.dtype('int32'), np.dtype('float32'))):
                    raise ValueError(f'{symbol} needs flat contiguous 32-bit inputs')
                packed.extend((ct.c_void_p(x.ctypes.data), ct.c_size_t(x.size)))
            elif isinstance(x, (int, np.integer)):
                if not -(1 << 31) <= int(x) < 1 << 31:
                    raise OverflowError(symbol)
                packed.append(ct.c_int32(x))
            elif isinstance(x, (float, np.floating)):
                packed.append(ct.c_float(x))
            else:
                raise TypeError((symbol, type(x)))
        code = getattr(self.obj, symbol)(*packed)
        if code != 1:
            raise ArithmeticError(f'{symbol} returned {code}')
        return code


def build(path, sources=None):
    out = Path(path).resolve()
    out.parent.mkdir(exist_ok=True, parents=True)
    sources = sources or sorted(ROOT.glob('*.blood'))
    with tempfile.TemporaryDirectory(prefix='simple-') as d:
        work = Path(d)
        names = []
        for f in map(Path, sources):
            if f.name == 'package.blood':
                continue
            names.extend(re.findall(r'@export\("([a-zA-Z0-9_]+)"\)', f.read_text()))
            shutil.copyfile(f, work/f.name)
        # Encode the ABI width in the exported symbol. A wrong width would
        # reinterpret every array and could write beyond a caller's buffers.
        tag = 'osprey_float32_v1'
        names.append(tag)
        (work/'abi.blood').write_text(f'namespace simple\n@export("{tag}")\npub fn {tag}() -> i32 {{ 1 }}\n')
        import json
        (work/'package.blood').write_text('Package { name: "simple", version: "0.1.0", ffi: Ffi { symbols: '
                                          +json.dumps(names)+' } }\n')
        subprocess.run(['blood','build','--release','--emit','cdylib','-o',str(out)],
                       cwd=work, check=True)
    return Library(out)


if __name__ == '__main__':
    import sys
    build(sys.argv[1], sys.argv[2:])
