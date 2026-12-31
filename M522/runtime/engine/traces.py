"""Osprey M5.20 • particle paths for symmetric powered cruise cases.

Usage: python traces.py --self-test
       python traces.py --model /tmp/m5183/reference/model.json \
           --skin-dir ../M5184/evidence s10c r10c s8c r8c
Each case is read from $TRIM_WORK/<name>/case (default /tmp/osprey85).
Needs Python 3.11+, VTK 9.3 and NumPy. No remote data or solver required.
All geometry in the seed definitions is in body-frame mm on the solved +y side.
The paths are visualization samples, not unsteady trajectories or a statistic.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

os.environ.setdefault('VTK_SMP_MAX_THREADS', '1')
import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy, numpy_to_vtk, numpy_to_vtkIdTypeArray

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get('TRIM_WORK', '/tmp/osprey85'))
STEP_MM = 2.
MAX_LEG_MM = 540.


def sha(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def seeds(model=None, spec=None):
    """13 base regions plus local seeds at any ducts and belly fins.

    The yoke, skids, nacelle and rudder are all on the actual G025 grid.
    Labels refer to the seed neighbourhood, not an isolated cause of a wake.
    The active 12-inch disk is centered at (-246,352,-78).
    """
    rows = []
    def add(key, label, center, radius, xmin, xmax, cloud):
        rows.append((dict(id=key, label=label, center=center, radius=radius),
                     (xmin, xmax), np.array(cloud, float)))
    def ring(x,y,z,ry,rz,n):
        return [(x,y+ry*np.cos(t),z+rz*np.sin(t))
                for t in np.arange(n)*2*np.pi/n]
    def seq(a,b,n):
        return enumerate(np.linspace(a,b,n))

    add('nose','Nose',[-370,50,-112],310,-690,-95,
        [(-300, r*np.cos(t), -112+r*np.sin(t))
         for r in [98,116] for t in np.linspace(-1.49,1.49,13)])
    add('root','Wing root',[70,156,-73],345,-255,425,
        [(56,y,z) for j,y in seq(103,260,13)
         for z in (-33+4*(j%3),-112+.18*(y-103)-4*(j%3))])
    add('disk','Propeller disk',[-158,352,-78],315,-435,140,
        ring(-244,352,-78,55,55,6)+ring(-244,352,-78,98,98,11)+
        ring(-244,352,-78,140,140,15))
    add('nacelle','Motor nacelle',[-113,352,-78],238,-347,147,
        ring(-210,352,-78,25,25,14)+ring(-89,352,-78,32,28,12))
    add('wing','Outer wing',[123,584,-56],333,-170,446,
        [(92,y,z) for j,y in seq(400,785,15)
         for z in (-35+3*(j%4),-78-4*(j%4))])
    add('tip','Wingtip',[234,877,-22],386,-130,644,
        ring(278,886,-14,13,12,12)+ring(278,886,-14,30,24,12)+
        [(180,y,z) for y in (810,845,867) for z in (-66,0)])
    add('camera','Camera',[110,20,-218],227,-115,350,
        [(67, y, -249-3*(j%4)) for j,y in seq(4,48,8)]+
        [(116,y,z) for j,y in seq(5,53,7) for z in (-208,-225,-240)])
    add('gear','Skid',[10,84,-230],338,-302,350,
        ring(-132,84,-260,15,16,10)+
        [(x,84+dy,z) for x in (-140,140) for dy in (-14,14)
         for z in (-187,-208,-229,-247)])
    add('pod','Pod exit',[330,40,-118],297,38,624,
        [(475,y,-117+dz) for j,y in seq(4,71,7)
         for dz in (-28,-11,11,28)])
    add('boom','Tail boom',[455,352,-78],349,129,785,
        ring(389,352,-78,18,15,14)+ring(637,352,-78,18,17,14))
    add('rear','Rear motor',[545,24,-59],244,317,795,
        [(592,y,z) for j,y in seq(3,49,6)
         for z in (-31,-51,-66,-78,-94)])
    add('rudder','Fin & rudder',[841,352,-9],245,588,1112,
        [(815,352+side*(10+3*(j%3)),z) for j,z in seq(-58,53,11)
         for side in (-1,1)]+[(919,352,z) for j,z in seq(-44,45,6)])
    add('elevator','Elevator',[831,176,-80],329,545,1161,
        [(821,y,-79+side*(11+3*(j%3))) for j,y in seq(16,326,14)
         for side in (-1,1)])
    if model is None and spec is None:
        return rows
    return adapt(rows, model or {}, spec or {})


def adapt(rows, model, spec):
    """Move the G025 neighbourhoods for related geometries, in body mm.

    Accept the case model.json or a parameter-only record. Prefer actual disk
    loading centre and diameter to CAD propeller placeholders. The stage here
    supports symmetric longitudinal cruise at zero pivot tilt.
    """
    p = model.get('p',{})
    if abs(p.get('tilt',0))>1.e-8:
        raise ValueError('Upright disk seeds require zero pivot tilt')
    parts = {a['name']:a for a in model.get('parts',[])}
    src = spec.get('source',{})
    disk = spec.get('disk_audit',src.get('audit',{}))
    center = disk.get('center_m')
    boom = p.get('boom',352)
    if center is not None:
        hub = np.array(center)*1000
    else:
        hub = np.array([p.get('pivotX',-136)-110,p.get('station',boom),p.get('pivotZ',-78)])
    prop = re.search(r'([\d.]+)x[\d.]+',spec.get('key',src.get('map','')))
    scale = float(prop[1])/12 if prop else p.get('prop',12)/12
    span = p.get('span',1800)/2
    tail = p.get('tailX',787)
    fin = p.get('fin',133)
    rx = p.get('rearX',545)
    drum = parts.get('Camera_Drum',{}).get('a',[p.get('camX',74),0,-223+p.get('cam',0)])
    wing_z = p.get('wingZ',-60)+60
    sweep = np.tan(np.deg2rad(p.get('sweep',0)))
    rise = np.tan(np.deg2rad(p.get('dihedral',0)))

    def move(tag, xyz):
        x,y,z = xyz.T.copy()
        if tag in ('disk','nacelle'):
            s = scale if tag=='disk' else 1
            x += hub[0]+246
            y = hub[1] + (y-352)*s
            z = hub[2] + (z+78)*s
        elif tag in ('tip','wing','root'):
            if tag=='tip':
                y += span-900
                z += p.get('tip',61)-61
            elif tag=='wing':
                y *= span/900
            x += y*sweep
            z += wing_z+y*rise
        elif tag=='camera':
            x += drum[0]-74
            z += drum[2]+223
        elif tag=='rear':
            x += rx-545
            z += p.get('rearZ',-35)+35
        elif tag=='boom':
            x += np.interp(x,[245,545,787],[0,rx-545,tail-787])
            y += boom-352
        elif tag=='rudder':
            x += tail-787
            y += boom-352
            z = (z+78)*fin/133+p.get('tailZ',-78)
        elif tag=='elevator':
            x += tail-787
            z += p.get('tailZ',-78)+78
            y *= boom/352
        elif tag=='nose':
            x -= 102*(p.get('nose',1.11)-1.11)
            y *= p.get('width',1.035)/1.035
        elif tag=='pod':
            x += 165*(p.get('after',1)-1)
        return np.column_stack((x,y,z))

    for i,(meta,(lo,hi),pts) in enumerate(rows):
        key = meta['id']
        original = np.array([meta['center']],float)
        middle = move(key,original)
        dx = middle[0,0]-original[0,0]
        meta['center'] = middle[0].round(3).tolist()
        updated = move(key,pts)
        if np.min(updated[:,1])<0:
            raise ValueError('Seeds extend outside the symmetric half mesh')
        rows[i] = meta,(lo+dx,hi+dx),updated
    def local(key, label, seeds, start, end):
        seeds = np.asarray(seeds,dtype=float)
        if not len(seeds) or np.any(seeds[:,1]<=0) or not np.isfinite(seeds).all():
            raise ValueError('Invalid pod seeds '+key)
        center = np.mean(seeds,axis=0)
        meta = dict(id=key,label=label,center=center.round(3).tolist(),
                    radius=int(max(center[0]-start,end-center[0])+60),local=True)
        rows.append((meta,(float(start),float(end)),seeds))

    # Keep the main camera window attached to the actual pivot. The glass
    # seeds also follow tilt. All probes remain on the solved half mesh.
    lens=parts.get('Lens_Glass',{}).get('a')
    if lens is not None:
        tilt=np.deg2rad(p.get('tiltCam',0))
        extra=[np.array(lens)+[-10*np.cos(tilt)-h*np.sin(tilt),y,-10*np.sin(tilt)+h*np.cos(tilt)]
               for h in (-21,-12,0,10) for y in (4,16,27)]
        for i,(meta,extent,pts) in enumerate(rows):
            if meta['id']=='camera':
                rows[i]=meta,extent,np.vstack([pts,extra])
                break
    # Sample the starboard vane surfaces and their trailing edge. Vane
    # stations can move independently of the camera and exit.
    plume=[]
    for part in parts.values():
        if part.get('group')!='fins' or not part.get('sections'):continue
        vertices=np.asarray(part['sections'],float).reshape(-1,3)
        x,y,z=vertices.min(0)
        X,Y,Z=vertices.max(0)
        if y+Y<-.001:continue
        for dx in (8,27):
            plume.extend((X+dx,yy,zz) for yy in np.linspace(max(1.,y-6),Y+6,5)
                         for zz in (z-5,z+(Z-z)*.2,z+(Z-z)*.55))
        plume.extend((xx,yy,z-7) for xx in np.linspace(x,X,4)
                     for yy in (max(1.,y-4),Y+4))
    if plume:
        local('belly_fins','Belly fins',plume,min(a[0] for a in plume)-90,max(a[0] for a in plume)+165)
    paths=model.get('ductPaths') or (model.get('belly') or {}).get('ductInfo',{}).get('paths',[])
    if paths:
        # Sample *inside* the duct at several axial stations. A twin
        # has one common trunk plus separate outlet paths. Drop the port
        # branch because velocities are mirrored for the gallery.
        xmin=min(path[0][0] for path in paths)
        xmax=max(path[-1][0] for path in paths)
        through=[];discharge=[]
        for path in paths:
            if path[-1][1]<-.01:continue
            def section(row):
                x,y,z,w,h=row[:5]
                across=(.08,.21,.32) if abs(y)<.01 else (-.22,0,.22)
                return [(x,y+w*j,z+h*k) for j in across for k in (-.25,0,.25) if y+w*j>.25]
            for t in (.21,.51,.83):
                through.extend(section(path[int(round((len(path)-1)*t))]))
            if abs(path[-1][0]-xmax)<.01:
                # Follow both the internal lip and its exterior jet.
                discharge.extend(section(path[max(0,len(path)-3)]))
                for d in (6,18):
                    discharge.extend((x+d,y,z) for x,y,z in section(path[-1]))
        if through: local('duct','Duct interior',through,xmin-70,xmax+150)
        if discharge: local('outlet','Duct outlet',discharge,xmax-100,xmax+235)
    return rows


def volume(case, step):
    """Read the selected field and its wall without modifying the CFD case."""
    if step <= 0:
        raise ValueError('Require a solved field')
    with (case/str(step)/'U').open('rb') as f:
        header = f.read(2048)
    declared = int(re.search(rb'internalField\s+nonuniform\s+List<vector>\s+(\d+)', header)[1])
    if not re.search(rb'dimensions\s*\[0 1 -1 0 0 0 0\]', header):
        raise ValueError('Expected U in m/s')
    if not re.search(rb'\bmid\s*\{\s*type\s+symmetry(?:Plane)?\s*;',
                     (case/'constant/polyMesh/boundary').read_bytes()):
        raise ValueError('Expected mid symmetry')
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for part in ['constant', 'system', str(step)]:
            (base/part).symlink_to((case/part).resolve(), target_is_directory=True)
        stub = base/'sample.foam'
        stub.touch()
        r = vtk.vtkOpenFOAMReader()
        r.SetFileName(str(stub))
        r.ListTimeStepsByControlDictOff()
        r.CreateCellToPointOn()
        r.Use64BitFloatsOn()
        if hasattr(r,"DecomposePolyhedraOff"):r.DecomposePolyhedraOff()
        r.UpdateInformation()
        r.DisableAllCellArrays()
        r.SetCellArrayStatus('U', 1)
        r.EnableAllPatchArrays()
        if vtk_to_numpy(r.GetTimeValues()).tolist() != [float(step)]:
            raise ValueError('Unexpected iteration')
        r.UpdateTimeStep(float(step))
        grid = r.GetOutput().GetBlock(0)
        patches = r.GetOutput().GetBlock(1)
        wall, = [patches.GetBlock(i) for i in range(patches.GetNumberOfBlocks())
                 if patches.GetMetaData(i).Get(vtk.vtkCompositeDataSet.NAME()) == 'body']
        if grid.GetNumberOfCells() != declared or abs(grid.GetBounds()[2]) > 1.e-6:
            raise ValueError('Unexpected mesh')
        grid.GetPointData().SetActiveVectors('U')
        if not np.isfinite(vtk_to_numpy(grid.GetPointData().GetVectors())).all():
            raise ValueError('Nonfinite point velocity')
    return grid, wall


def cloud(points):
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points)*.001, deep=True))
    source = vtk.vtkPolyData()
    source.SetPoints(pts)
    return source


def trajectories(grid, seeds_mm, windows):
    tracer = vtk.vtkStreamTracer()
    tracer.SetInputData(grid)
    tracer.SetSourceData(cloud(seeds_mm))
    tracer.SetInterpolatorTypeToCellLocator()
    tracer.SetIntegrationStepUnit(vtk.vtkStreamTracer.LENGTH_UNIT)
    tracer.SetInitialIntegrationStep(STEP_MM/1000)
    tracer.SetMaximumNumberOfSteps(int(MAX_LEG_MM/STEP_MM)+3)
    tracer.SetMaximumPropagation(MAX_LEG_MM/1000)
    tracer.SetIntegratorTypeToRungeKutta4()
    tracer.SetIntegrationDirectionToBoth()
    tracer.SetComputeVorticity(False)
    tracer.SetTerminalSpeed(.4)
    tracer.Update()
    out = tracer.GetOutput()
    if out.GetNumberOfLines() == 0:
        raise ValueError('No streamlines')
    seed_ids = vtk_to_numpy(out.GetCellData().GetArray('SeedIds'))
    offsets = vtk_to_numpy(out.GetLines().GetOffsetsArray())
    links = vtk_to_numpy(out.GetLines().GetConnectivityArray())
    time = vtk_to_numpy(out.GetPointData().GetArray('IntegrationTime'))
    xyz = vtk_to_numpy(out.GetPoints().GetData()).astype(float)*1000.
    speed = np.linalg.norm(vtk_to_numpy(out.GetPointData().GetArray('U')),axis=1)
    if not np.isfinite(xyz).all() or not np.isfinite(speed).all():
        raise ValueError('Nonfinite streamline')
    legs = {}
    for sid,a,b in zip(seed_ids,offsets[:-1],offsets[1:]):
        ids = links[a:b]
        lo,hi = windows[sid]
        outside = np.flatnonzero((xyz[ids,0]<lo)|(xyz[ids,0]>hi)|(xyz[ids,1]<0))
        if len(outside):
            ids = ids[:outside[0]]
        if len(ids)>1:
            legs.setdefault(int(sid),{})[np.sign(time[ids[-1]])] = ids
    empty = np.array([],int)
    for sid,v in sorted(legs.items()):
        neg,pos = v.get(-1,empty)[::-1],v.get(1,empty)
        join = max(len(neg)-1,0)
        ids = np.r_[neg, pos[1:] if len(neg) else pos]
        if len(ids)<16:
            continue
        raw = xyz[ids]
        if np.linalg.norm(raw[join]-seeds_mm[sid])>.002:
            raise ValueError('Wrong seed index')
        # Keep high curvature and rapid velocity changes at the raw resolution.
        keep = np.arange(len(ids))%5==0
        keep[[join,-1]] = True
        keep[1:-1] |= np.linalg.norm(np.diff(raw,n=2,axis=0),axis=1)>.032
        keep[1:-1] |= np.abs(np.diff(speed[ids],n=2))>.035
        keep[:-1] |= np.abs(np.diff(speed[ids]))>.25
        # Avoid a duplicate endpoint or near-zero elapsed increment.
        pts = np.round(raw[keep],1)
        if len(pts)>2 and np.linalg.norm(pts[-1]-pts[-2])<.4:
            pts = pts[:-1]
        if len(pts)>=6:
            yield sid, int(keep[:join].sum()), pts


def probe(grid, points, audit=None):
    # Carry containing cell IDs independently from the point interpolation.
    # Polyhedral weights can extrapolate on concave cells at a snapped wall.
    # Where any component leaves the nodal envelope, take the solved cell U.
    cells = grid.GetCellData()
    ids = numpy_to_vtk(np.arange(grid.GetNumberOfCells(),dtype=np.int64),deep=True)
    ids.SetName('trace_cell_id')
    cells.AddArray(ids)
    filt = vtk.vtkProbeFilter()
    filt.SetInputData(cloud(points))
    filt.SetSourceData(grid)
    filt.ComputeToleranceOff()
    filt.SetTolerance(1.e-8)
    filt.SetCellLocatorPrototype(vtk.vtkCellLocator())
    filt.Update()
    pd = filt.GetOutput().GetPointData()
    valid = vtk_to_numpy(pd.GetArray('vtkValidPointMask')).astype(bool)
    vel = vtk_to_numpy(pd.GetArray('U')).copy()
    ix = np.flatnonzero(valid)
    if cells.GetArray('U') is not None and len(ix):
        owner = vtk_to_numpy(pd.GetArray('trace_cell_id'))[ix]
        arrays = grid.GetCells()
        start = vtk_to_numpy(arrays.GetOffsetsArray())
        conn = vtk_to_numpy(arrays.GetConnectivityArray())
        count = start[owner+1]-start[owner]
        offs = np.cumsum(count)-count
        flat = np.repeat(start[owner]-offs,count)+np.arange(count.sum())
        stencil = vtk_to_numpy(grid.GetPointData().GetVectors())[conn[flat]]
        lo = np.minimum.reduceat(stencil,offs,axis=0)
        hi = np.maximum.reduceat(stencil,offs,axis=0)
        outside = np.any((vel[ix]<lo-1.e-5)|(vel[ix]>hi+1.e-5),axis=1)
        if audit is not None:
            audit['cell_fallbacks'] = int(outside.sum())
        vel[ix[outside]] = vtk_to_numpy(cells.GetArray('U'))[owner[outside]]
    cells.RemoveArray('trace_cell_id')
    speed = np.linalg.norm(vel,axis=1)
    return valid, speed


def displayed_skin(path):
    """Recreate the 0.05 mm-quantized gallery triangle surface for extra checks."""
    with np.load(path) as a:
        xyz = np.rint(a['vertices']*20000.)/20000.
        tri = np.ascontiguousarray(a['triangles'],dtype=np.int64).ravel()
    vertices = vtk.vtkPoints()
    vertices.SetData(numpy_to_vtk(xyz,deep=True))
    cells = vtk.vtkCellArray()
    cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(tri)+1,3,dtype=np.int64),deep=True),
                  numpy_to_vtkIdTypeArray(tri,deep=True))
    surface = vtk.vtkPolyData()
    surface.SetPoints(vertices)
    surface.SetPolys(cells)
    return surface


def walltest(wall):
    # Check each displayed chord, since thinning may cut across a wall even
    # when every sampled vertex is fluid. Work on the actual CFD body patch.
    triangles = vtk.vtkTriangleFilter()
    triangles.SetInputData(wall)
    triangles.Update()
    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(triangles.GetOutput())
    locator.BuildLocator()
    t,subid,cellid = vtk.reference(0.),vtk.reference(0),vtk.reference(0)
    point,pc = [0.]*3,[0.]*3
    cell = vtk.vtkGenericCell()
    def hit(a,b):
        return bool(locator.IntersectWithLine(a,b,1.e-8,t,point,pc,subid,cellid,cell))
    return hit


def encode(xyz, speed):
    # Units mm / (m/s) give ms. Integrate reciprocal speed along stored
    # chords, restarting time at zero after the final clip. No teleport leg.
    gap = np.linalg.norm(np.diff(xyz,axis=0),axis=1)
    if gap.max()>10.25 or gap.min()<.3:
        raise ValueError('Unexpected path discontinuity')
    dt = .5*gap*(1/speed[1:]+1/speed[:-1])
    time = np.r_[0, np.cumsum(dt)]
    if time[-1]>327.67:
        return None
    scaled = np.rint(np.column_stack((xyz,speed,time))*[10,10,10,100,100])
    if np.abs(scaled).max()>32767 or not (np.diff(scaled[:,4])>0).all():
        raise ValueError('Overflow or non-monotone times')
    packed = scaled.astype('<i2')
    payload = base64.b64encode(packed.tobytes()).decode()
    assert np.array_equal(np.frombuffer(base64.b64decode(payload),'<i2').reshape(-1,5),packed)
    return payload


def extract(name, path, output, model_file=None, skin_file=None):
    spec = json.loads((path/'spec.json').read_text())
    step = spec['steps']
    case = path/'case'
    mesh_hash = sha(case/'constant/polyMesh/points')
    if spec['full'] or spec['name']!=name or mesh_hash!=spec.get('mesh_sha',spec.get('mesh')):
        raise ValueError('Wrong model, mesh or projected side')
    ufile = case/str(step)/'U'
    digest = sha(ufile)
    grid, wall = volume(case,step)
    if grid.GetNumberOfCells()!=spec['cells']:
        raise ValueError('Case and spec cell counts differ')
    if model_file is None and (path/'model.json').exists():
        model_file = path/'model.json'
    model = json.loads(model_file.read_text()) if model_file else {}
    groups = seeds(model,spec)
    coords = np.concatenate([pts for _,_,pts in groups])
    windows = [win for _,win,pts in groups for _ in pts]
    labels = [meta for meta,_,pts in groups for _ in pts]
    for meta,_,pts in groups:
        meta.update(paths=[],seeds=len(pts))
    stream = list(trajectories(grid,coords,windows))
    points = np.vstack([p for _,_,p in stream])
    audit = {}
    valid,speeds = probe(grid,points,audit)
    if not np.isfinite(speeds[valid]).all():
        raise ValueError('Nonfinite interpolated speed')
    body = walltest(wall)
    skin = walltest(displayed_skin(skin_file)) if skin_file is not None else None
    def hit(a,b):
        return body(a,b) or (skin is not None and skin(a,b))
    cursor, clipped = 0, 0
    values = []
    for sid,j,pts in stream:
        speed = speeds[cursor:cursor+len(pts)]
        good = valid[cursor:cursor+len(pts)] & (speed>=.4)
        cursor += len(pts)
        if j>=len(pts) or not good[j]:
            continue
        # Retain only the fluid interval contiguous with the seed.
        m = pts*.001
        gap = np.linalg.norm(np.diff(pts,axis=0),axis=1)
        connected = (gap>=.3)&(gap<=10.25)
        a,b = j,j+1
        while a and connected[a-1] and good[a-1] and not hit(m[a-1],m[a]):
            a -= 1
        while b<len(pts) and connected[b-1] and good[b] and not hit(m[b-1],m[b]):
            b += 1
        clipped += int(a>0 or b<len(pts))
        if b-a<6:
            continue
        payload = encode(pts[a:b], speed[a:b])
        if payload:
            labels[sid]['paths'].append(payload)
            values.extend(speed[a:b])
    if cursor!=len(points) or digest!=sha(ufile):
        raise ValueError('Field changed or incomplete extraction')
    counts = {meta['id']:len(meta['paths']) for meta,_,_ in groups}
    # Low speed, wall clipping or a resolved recirculation bubble can leave
    # too few paths in a localized region. Omit empty groups and report
    # the counts, without losing valid paths from the rest of the aircraft.
    if any(counts[a['id']]<15 for a,_,_ in groups if not a.get('local')):
        raise ValueError(f'Too few base fluid paths {counts}')
    sparse={k:v for k,v in counts.items() if v<15}
    data = dict(id=name,iteration=step,half=True,cells=spec['cells'],u_sha256=digest,
                mesh_sha256=mesh_hash,vtk=vtk.vtkVersion().GetVTKVersion(),
                display_sha256=sha(skin_file) if skin_file else None,
                model_sha256=sha(model_file) if model_file else None,
                format='Base64 int16le [x,y,z,speed,elapsed] per vertex in 0.1 mm, 0.01 m/s and 0.01 ms. Mirror y for display.',
                method='3D RK4 in steady U interpolated to mesh points. Bidirectional 2 mm integration. Display chords up to 10.25 mm, clipped at walls and invalid fluid probes. Speed re-probed on rounded positions, using cell U if interpolation exceeds the local vertex component range. Elapsed time integrates inverse speed along chords.',
                **audit,
                count=sum(counts.values()), points=len(values), clipped=clipped,
                speed=[round(float(f(values)),2) for f in (min,max)],
                sparse_regions=sparse, regions=[meta for meta,_,_ in groups if meta['paths']])
    output.parent.mkdir(exist_ok=True,parents=True)
    blob = json.dumps(data,separators=(',',':'),allow_nan=False)
    if len(blob)>1_000_000:
        raise ValueError('Particle budget exceeded')
    tmp = output.with_suffix('.tmp')
    tmp.write_text(blob)
    tmp.replace(output)
    print(name,counts,data['count'],data['points'],data['speed'],clipped,'clipped',len(blob),'bytes',flush=True)
    return data


def self_test():
    """Check units and direction against a known helix, and test wall clipping."""
    grid = vtk.vtkImageData()
    grid.SetOrigin(-.55,0.,-.12)
    grid.SetSpacing(.01,.01,.01)
    grid.SetDimensions(111,25,25)
    k,j,i = np.indices((25,25,111))
    # Axial speed 15 m/s, angular velocity 80 rad/s about y=120 mm, z=0.
    u = np.stack([np.full_like(i,15.),-(k-12)*.8,(j-12)*.8],-1).reshape(-1,3)
    vec = numpy_to_vtk(u,deep=True)
    vec.SetName('U')
    grid.GetPointData().SetVectors(vec)
    source = np.array([[0.,180.,0.]])
    sid,join,p = next(trajectories(grid,source,[(-430,430)]))
    assert sid==0 and np.array_equal(p[join],source[0]) and np.diff(p[:,0]).min()>0
    ok,speed = probe(grid,p)
    assert ok.all()
    q = np.frombuffer(base64.b64decode(encode(p,speed)),'<i2').reshape(-1,5)
    analytic_ms = (p[:,0]-p[0,0])/15
    err_t = np.max(abs(q[:,4]*.01-analytic_ms))
    angle = p[:,0]*.001*80/15
    expected = np.column_stack([120+60*np.cos(angle),60*np.sin(angle)])
    err_p = np.max(abs(p[:,1:]-expected))
    assert err_t<.04 and err_p<.1
    print('Analytic helix',len(q),'vertices, maximum timing error',err_t,
          'ms, maximum component error',err_p,'mm')
    box = vtk.vtkCubeSource()
    box.SetBounds(-.003,.003,.001,.01,.001,.01)
    box.Update()
    hit = walltest(box.GetOutput())
    assert hit([-.005,.005,.005],[.005,.005,.005])
    assert not hit([-.005,.015,.005],[.005,.015,.005])
    print('Wall intersection and unobstructed segment checks passed')


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('names',nargs='*')
    ap.add_argument('--self-test',action='store_true')
    ap.add_argument('--work',type=Path,default=WORK)
    ap.add_argument('--out',type=Path,default=HERE/'paths')
    ap.add_argument('--model',type=Path,help='Model JSON for related geometries. Defaults to case model.json or G025 dimensions.')
    ap.add_argument('--skin-dir',type=Path,help='Directory of <id>-fields.npz archives. Check displayed triangles as well as volume boundaries.')
    args = ap.parse_args()
    if args.self_test:
        self_test()
    elif not args.names:
        ap.error('Supply at least one case name or --self-test.')
    for name in args.names:
        skin = args.skin_dir/(name+'-fields.npz') if args.skin_dir else None
        extract(name,args.work/name,args.out/(name+'.json'),args.model,skin)
