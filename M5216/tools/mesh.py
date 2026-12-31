"""Read the binary little-endian G025 reference export from OpenFOAM v1912."""
import re
import numpy as np


def array(buf, dtype='<i4', width=1, offset=0):
    m = re.compile(rb'\n(\d+)\n\(').search(buf, offset)
    if not m: raise ValueError("Missing binary OpenFOAM list")
    a=np.frombuffer(buf,dtype,int(m[1])*width,m.end())
    return a.reshape(-1,width) if width>1 else a,m.end()+a.nbytes


def field(path,width=1):
    buf=path.read_bytes()
    if not re.search(rb'format\s+binary;',buf[:1500]) or b'LSB;label=32;scalar=64' not in buf[:1500]:
        raise ValueError('Expected v1912 binary little-endian label32 scalar64 '+str(path))
    return array(buf,'<f8',width)[0]


def ghost_values(poly,path,own,internal,p):
    bc=path.read_bytes().split(b'boundaryField')[-1].decode()
    patches=(poly/'boundary').read_text()
    cursor=internal
    ghost=np.empty(len(own)-internal)
    for name,kind in [('far','zeroGradient'),('outlet','fixedValue'),('mid','symmetry'),('body','zeroGradient')]:
        desc=re.search(r'\b'+name+r'\s*\{([^{}]*)\}',patches)[1]
        mode=re.search(r'\b'+name+r'\s*\{([^{}]*)\}',bc)[1]
        count=int(re.search(r'nFaces\s+(\d+);',desc)[1])
        if int(re.search(r'startFace\s+(\d+);',desc)[1])!=cursor or not re.search(r'type\s+'+kind+r';',mode):
            raise ValueError('Unexpected patch '+name)
        if kind=='fixedValue' and not re.search(r'value\s+uniform\s+0;',mode):
            raise ValueError('Expected zero pressure at outlet')
        ghost[cursor-internal:cursor-internal+count]=0 if kind=='fixedValue' else p[own[cursor:cursor+count]]
        cursor+=count
    if cursor!=len(own): raise ValueError('Unexpected boundary faces')
    return ghost
