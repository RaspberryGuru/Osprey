"""Admit only the case template implemented by the native kernels."""
import hashlib
import re


def hashes(root):
    files = ['case/constant/polyMesh/'+x for x in ('points','faces','owner','neighbour','boundary')]
    files += ['case/constant/'+x for x in ('diskAcceleration','transportProperties','turbulenceProperties')]
    files += ['case/0/'+x for x in ('U','p','k','omega','nut')]
    files += ['case/system/fvSolution','case/system/fvSchemes','mass.json']
    files += [x for x in ('op.json','model.json','spec.json') if (root/x).exists()]
    result = {}
    for key in files:
        h = hashlib.sha256()
        with (root/key).open('rb') as f:
            for block in iter(lambda:f.read(1048576),b''):
                h.update(block)
        result[key] = h.hexdigest()
    return result


def check(case):
    settings = {
        'system/fvSolution': ['tolerance 1e-7;', 'relTol 0.01;', 'nNonOrthogonalCorrectors 0;',
                              'p 0.3;', 'U 0.7;', 'k 0.6;', 'omega 0.6;'],
        'system/fvSchemes': ['steadyState;', 'cellLimited Gauss linear 1;',
                             'limited 0.5;', *['div(phi,'+x+') bounded Gauss upwind;' for x in ('U','k','omega')]],
        'constant/transportProperties': ['transportModel Newtonian;', '1.51e-5;'],
        'constant/turbulenceProperties': ['RASModel kOmegaSST;', 'turbulence on;']
    }
    for name, required in settings.items():
        body = ' '.join((case/name).read_text().split())
        for expr in required:
            if expr not in body:
                raise ValueError(f'Unsupported case. Expected {expr} in {name}')
    for name, types in {
        'U': ('fixedValue','zeroGradient','noSlip'), 'p': ('zeroGradient','fixedValue','zeroGradient'),
        'k': ('fixedValue','zeroGradient','kqRWallFunction'),
        'omega': ('fixedValue','zeroGradient','omegaWallFunction'),
        'nut': ('calculated','calculated','nutkWallFunction')
    }.items():
        text = (case/'0'/name).read_text()
        for key,typ in zip(('far','outlet','body','mid'), (*types,'symmetry')):
            m = re.search(r'\b'+key+r'\s*\{\s*type\s+(\w+)\s*;([^}]*)\}', text)
            if not m or m[1]!=typ:
                raise ValueError(f'Unsupported {name} patch {key}')
            if typ=='fixedValue':
                field = re.search(r'internalField\s+uniform\s+([^;]+);',text)
                value = re.search(r'value\s+uniform\s+([^;]+);',m[2])
                if not value or not field or value[1].split()!=field[1].split() or (
                        name=='p' and value[1].strip()!='0'):
                    raise ValueError(f'Unsupported {name} fixed value')
