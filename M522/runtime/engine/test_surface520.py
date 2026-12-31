"""Native geometry regression. No CFD solve and no writes to the campaign."""
import json
import os
from pathlib import Path
import shutil
import tempfile

import mesh517 as mesh
import pop517 as pop


def synthetic(root, env, ring, *, close=True, copies=1):
    # An octahedron with crossing equator edges remains a single, oriented,
    # topologically closed shell. A topology-only test would accept it.
    faces = []
    for i in range(copies):
        dx = 4*i
        for top in (True, False):
            apex = (dx, 0, 1 if top else -1)
            points = [(x+dx, y, 0) for x,y in ring]
            if not top:
                points.reverse()
            faces.extend((apex, a, b) for a,b in zip(points, points[1:] + points[:1]))
    if not close:
        faces.pop()
    dest = root/'case/constant/triSurface/body.stl'
    with dest.open('w') as out:
        print('solid body', file=out)
        for face in faces:
            print('facet normal 0 0 0\nouter loop', file=out)
            for point in face:
                print('vertex', *point, file=out)
            print('endloop\nendfacet', file=out)
        print('endsolid body', file=out)
    return mesh.validate_skin(root, env, len(faces))


def main():
    env = {k:v for k,v in os.environ.items() if k!='PWD'}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        pop.build(pop.baseline(), root)
        shutil.copytree(mesh.home/'base', root/'case')
        info = mesh.checked_skin(root, env, json.loads((root/'model.json').read_text()))
        assert info['simplify_mm']==.001 and info['faces']==17686, info
        assert info['validation']['cgal_self_intersections']==0
        print('G025 surface PASS', info['faces'], 'triangles', info['validation'], flush=True)
        a,b,c,d = (1,0),(0,1),(-1,0),(0,-1)
        good = [a,b,c,d]
        assert synthetic(root,env,good)['checked_faces']==8
        for ring,kwargs,expected in [
            ([a,c,b,d], {}, 'CGAL self-intersection'),
            (good, {'close':False}, 'OpenFOAM open surface'),
            (good, {'copies':2}, 'OpenFOAM disconnected skin'),
        ]:
            try:
                synthetic(root,env,ring,**kwargs)
            except mesh.MeshReject as exc:
                assert expected in str(exc), (expected, str(exc))
                print('Rejected as expected:', exc)
            else:
                raise AssertionError('Missed '+expected)
    print('Surface regression PASS')


if __name__=='__main__':
    main()
