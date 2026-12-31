"""M5.20 compact planform and speed-section graphics. OpenFOAM FP64, label32."""
import math
import re
from pathlib import Path
from time import perf_counter

import numpy as np


def _require(ok, message):
    if not ok:
        raise ValueError('OpenFOAM image reader: '+message)


def _header(path, kind):
    with path.open('rb') as f:
        raw = f.read(4096)
    h = re.search(rb'\bFoamFile\s*\{([^{}]*)\}', raw)
    _require(h and all(re.search(expr,h[1]) for expr in (
        rb'\bformat\s+binary\s*;',rb'\barch\s+"LSB;label=32;scalar=64"\s*;',
        rb'\bclass\s+'+kind+rb'\s*;',rb'\bobject\s+'+path.name.encode()+rb'\s*;')),
        'expected binary LSB 32/64 '+kind.decode()+' in '+path.name)
    return raw


def _array(path, dtype, ncomp=1, start=0):
    with path.open('rb') as f:
        f.seek(start)
        m = re.search(rb'(?:^|\s)(\d+)\s*\(', f.read(4096))
        _require(m and 0 < int(m[1]) <= 200000000, 'invalid count in '+path.name)
        n = int(m[1])
        offset = start + m.end()
        end = offset + n * ncomp * np.dtype(dtype).itemsize
        f.seek(end)
        _require(f.read(1)==b')','inconsistent array length in '+path.name)
    return np.memmap(path,dtype=dtype,mode='r',offset=offset,
                     shape=(n,ncomp) if ncomp>1 else (n,)), end+1


def field(path, ncomp=1):
    """Map an internal volScalarField or volVectorField; shape (n,) or (n,3)."""
    path = Path(path)
    _require(ncomp in (1,3), 'expected scalar or 3-vector')
    raw = _header(path, b'volVectorField' if ncomp==3 else b'volScalarField')
    m = re.search(rb'\binternalField\s+nonuniform\s+(?:List<\w+>|\w+)\s*', raw)
    _require(m, 'nonuniform internal field required in '+path.name)
    return _array(path,'<f8',ncomp,start=m.end())[0]


class Mesh:
    """Read-only, demand-paged face topology of the M5.20 half-domain case."""
    def __init__(self,d):
        p = Path(d)/'constant/polyMesh'
        _header(p/'points', b'vectorField')
        _header(p/'faces', b'faceCompactList')
        raw = _header(p/'owner', b'labelList')
        _header(p/'neighbour', b'labelList')
        self.xyz = _array(p/'points','<f8',3)[0]
        self.off,end = _array(p/'faces','<i4')
        self.ids = _array(p/'faces','<i4',start=end)[0]
        self.owner = _array(p/'owner','<i4')[0]
        self.neighbour = _array(p/'neighbour','<i4')[0]
        counts = dict(re.findall(rb'\b(nPoints|nCells|nFaces|nInternalFaces):\s*(\d+)',raw))
        self.n_cells = int(counts[b'nCells'])
        _require(int(counts[b'nPoints'])==len(self.xyz) and
                 int(counts[b'nFaces'])==len(self.owner)==len(self.off)-1 and
                 int(counts[b'nInternalFaces'])==len(self.neighbour) and
                 self.off[0]==0 and self.off[-1]==len(self.ids), 'inconsistent mesh dimensions')
        body = re.findall(rb'\bbody\s*\{([^{}]*)\}',(p/'boundary').read_bytes())
        _require(len(body)==1 and re.search(rb'\btype\s+wall\s*;',body[0]), 'one body wall required')
        self.body_start = int(re.search(rb'\bstartFace\s+(\d+)\s*;',body[0])[1])
        self.body_count = int(re.search(rb'\bnFaces\s+(\d+)\s*;',body[0])[1])
        _require(len(self.neighbour)<=self.body_start<len(self.owner) and
                 0<self.body_count<=len(self.owner)-self.body_start, 'invalid body extent')


# The renderer needs no plotting backend and no graphics device.
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageOps

_BG = '#0d1927'
_LINE = '#294154'
_TEXT = '#f2f6f9'
_MUTED = '#a9bfd0'
_ACCENT = '#69dcd5'
_W = 1840
_CPRESS = [(-1.6,'#7569ec'),(-1.2,'#447ce6'),(-.8,'#158fdc'),(-.4,'#52c6e2'),
           (-.15,'#acf0ef'),(0.,'#f5f6ee'),(.15,'#ffe19b'),(.4,'#ffae59'),
           (.8,'#f2563e'),(1.2,'#c52a50')]
_CWAKE = [(3,'#3b78de'),(9,'#35bdff'),(12,'#5ee7e3'),(15,'#ffe595'),(18,'#ffa054'),(21,'#ff654b')]
@lru_cache(None)
def _font(size, bold=False):
    name = 'DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    try:
        return ImageFont.truetype(name,size)
    except OSError:
        # Matplotlib ships these fonts even on minimal Colab images.
        from matplotlib import get_data_path
        return ImageFont.truetype(str(Path(get_data_path())/'fonts/ttf'/name),size)


def _text(pen,x,y,label,size=24,color=_TEXT,bold=False,anchor='lm'):
    pen.text((x,y),str(label),font=_font(size,bold),fill=color,anchor=anchor)


def _header_image(height,title,caption,speed,step):
    image = Image.new('RGB',(_W,height),_BG)
    draw = ImageDraw.Draw(image)
    _text(draw,52,40,'OSPREY    /    M5.20',21,_ACCENT,True)
    _text(draw,52,89,title,36,_TEXT,True)
    cap = ' '.join(str(caption).split())
    while len(cap)>4 and draw.textlength(cap,font=_font(24,True))>1000:
        cap=cap[:-2]+'…'
    _text(draw,_W-52,42,cap,24,_TEXT,True,'rm')
    _text(draw,_W-52,89,f'{speed:g} m/s     /     Iteration {step:,}     /     Steady flow',22,_MUTED,False,'rm')
    draw.line((52,129,_W-52,129),fill=_LINE,width=2)
    return image,draw


def _colors(values,scale):
    rgb = np.array([list(bytes.fromhex(c[1:])) for _,c in scale])
    xp = [t for t,_ in scale]
    return np.column_stack([np.interp(values,xp,channel) for channel in rgb.T]).round().astype(np.uint8)


def _bar(image,draw,y,scale,ticks,left,right):
    start, width = 358, _W-716
    lo,hi = scale[0][0],scale[-1][0]
    line = _colors(np.linspace(lo,hi,width),scale)
    image.paste(Image.fromarray(line[None,:,:]).resize((width,21)),(start,y))
    _text(draw,start-33,y+10,left,23,_TEXT,True,'rm')
    _text(draw,start+width+33,y+10,right,23,_TEXT,True,'lm')
    for tick in ticks:
        x = round(start+(width-1)*(tick-lo)/(hi-lo))
        draw.line((x,y+23,x,y+30),fill=_MUTED,width=2)
        label = ('≤' if tick==lo else '≥' if tick==hi else '')+('+' if tick>0 else '')+f'{tick:g}'.replace('-','−')
        _text(draw,x,y+48,label,21,_TEXT if tick==0 else _MUTED,tick==0,'mm')


def _body(m,pressure,speed):
    a,b = m.body_start,m.body_start+m.body_count
    bounds = m.off[a:b+1].astype(np.int64)
    ids = m.ids[bounds[0]:bounds[-1]]
    bounds -= bounds[0]
    first, last = bounds[:-1],bounds[1:]-1
    own = m.owner[a:b]
    _require(len(pressure)==m.n_cells and 0<=min(own) and max(own)<m.n_cells and
             np.diff(bounds).min()>=3 and ids.min()>=0 and ids.max()<len(m.xyz),'invalid wall addressing')
    pos = m.xyz[ids]
    cp = pressure[own]*(2./speed**2)
    _require(np.isfinite(cp).all() and np.isfinite(pos).all(), 'nonfinite pressure or vertex')
    nxt = np.arange(len(pos))+1
    nxt[last]=first
    area = .5*np.add.reduceat(np.cross(pos,pos[nxt]),first,axis=0)
    depth = np.add.reduceat(pos[:,2],first)/np.diff(bounds)
    return pos,first,last,depth,area,cp


def _pressure(m,case,speed,step,caption):
    path = case/'p'
    pressure = field(path)
    with path.open('rb') as f:
        f.seek(pressure.offset+pressure.nbytes)
        boundary = f.read(32768)
    _require(re.search(rb'\bbody\s*\{[^{}]*\btype\s+zeroGradient\s*;',boundary)
             and re.search(rb'\boutlet\s*\{[^{}]*\bvalue\s+uniform\s+0(?:\.0+)?\s*;',boundary),
             'expected zero-gradient body pressure and zero outlet reference')
    pos,first,last,depth,area,cp = _body(m,pressure,speed)
    size = np.linalg.norm(area,axis=1)
    clipped = (cp<_CPRESS[0][0]) | (cp>_CPRESS[-1][0])
    stats = dict(half_wall_faces=m.body_count,cp_min=float(cp.min()),cp_max=float(cp.max()),
                 clipped_area_pct=float(100*size[clipped].sum()/size.sum()),
                 cp_scale=[_CPRESS[0][0],_CPRESS[-1][0]])
    image,draw = _header_image(1098,'Surface pressure',caption,speed,step)
    # A wall face points out of the fluid and into the aircraft. Negative Az is upper.
    # Backface rejection then depth compositing removes occluded surfaces.
    rgb = [tuple(c) for c in _colors(cp,_CPRESS).tolist()]
    ss = 2
    points = np.rint((pos[:,[1,0]]+[0,.615])*(ss*400)).astype(np.int32).ravel().tolist()
    icon = None
    for center,sign,name in ((_W//4,1,'Upper surface'),(3*_W//4,-1,'Lower surface')):
        _text(draw,center,173,name,25,_TEXT,True,'mm')
        side = Image.new('RGB',(430*ss,680*ss),_BG)
        pen = ImageDraw.Draw(side)
        faces = np.flatnonzero(sign*area[:,2] < -1e-15)
        for i in faces[np.argsort(sign*depth[faces])]:
            pen.polygon(points[2*first[i]:2*last[i]+2], fill=rgb[i])
        side = side.resize((430,680),Image.Resampling.LANCZOS)
        image.paste(side,(center,197))
        image.paste(ImageOps.mirror(side),(center-430,197))
        if icon is None:
            mask = np.asarray(side).max(axis=2)>70
            icon = Image.fromarray(mask.astype(np.uint8)*255)
    draw.line((_W//2,239,_W//2,846),fill=_LINE,width=2)
    draw.line((52,908,_W-52,908),fill=_LINE,width=2)
    _text(draw,52,949,'Pressure coefficient   Cp',23,_TEXT,True)
    _text(draw,_W-52,949,'Nose at top   /   Mirrored half-span   /   White at Cp = 0',21,_MUTED,False,'rm')
    _bar(image,draw,991,_CPRESS,(-1.6,-1.2,-.8,-.4,0,.4,.8,1.2),'Suction','Overpressure')
    return image,icon,stats


def _intersections(m,planes,axis=1):
    """Intersect mesh edges with y=constant, attaching each hit to both adjacent cells."""
    slabs = np.searchsorted(planes,m.xyz[:,axis]).astype('i1')
    chunks = [[] for _ in planes]
    for start in range(0,len(m.owner),75000):
        ends = m.off[start:start+75001]
        ids = m.ids[ends[0]:ends[-1]]
        b = ends-ends[0]
        _require(ids.min()>=0 and ids.max()<len(m.xyz) and np.diff(b).min()>=3,
                 'inconsistent face addressing')
        nxt = np.arange(1,len(ids)+1,dtype='i4')
        nxt[b[1:]-1] = b[:-1]
        groups = slabs[ids]
        edges = np.flatnonzero(groups!=groups[nxt])
        if not len(edges):
            continue
        faces = start+np.searchsorted(b[1:],edges,side='right')
        aa,bb = m.xyz[ids[edges]],m.xyz[ids[nxt[edges]]]
        lo,hi = np.minimum(aa[:,axis],bb[:,axis]),np.maximum(aa[:,axis],bb[:,axis])
        for plane,hits in zip(planes,chunks):
            across = (lo<=plane)&(hi>plane)
            if not across.any():
                continue
            a = aa[across]
            v = bb[across]-a
            hits_xyz = a+v*((plane-a[:,axis])/v[:,axis])[:,None]
            f = faces[across]
            xy = hits_xyz[:,[1-axis,2]]
            hits.append((m.owner[f],xy))
            internal = f<len(m.neighbour)
            hits.append((m.neighbour[f[internal]], xy[internal]))
    return chunks


def _section(hits,velocity,speed,width,height,tail=None):
    """Planar polygons of intersected cells with piecewise constant velocity."""
    _require(hits, 'empty slice')
    ids = np.concatenate([p[0] for p in hits])
    xy = np.concatenate([p[1] for p in hits])
    _require(ids.min()>=0 and ids.max()<len(velocity) and np.isfinite(xy).all(),'invalid cut cells')
    idx = np.argsort(ids,kind='stable')
    xy,ids = xy[idx],ids[idx]
    bounds = np.r_[0,1+np.flatnonzero(np.diff(ids)),len(ids)]
    counts,first = np.diff(bounds),bounds[:-1]
    centers = np.add.reduceat(xy,first,axis=0)/counts[:,None]
    offsets = xy - np.repeat(centers,counts,axis=0)
    order = np.lexsort((np.arctan2(offsets[:,1],offsets[:,0]),ids))
    xy = xy[order]
    u = velocity[ids[first]]
    _require(np.isfinite(u).all(), 'nonfinite cut velocity')
    if tail is not None:
        from scipy.spatial import cKDTree
        y,z=np.meshgrid(np.arange(.0025,(tail['boom']-16)*.001,.005),tail['tailZ']*.001+np.arange(-.0175,.020,.005))
        distance,k=cKDTree(centers).query(np.column_stack([y.ravel(),z.ravel()]))
        ok=distance<.02
        if ok.mean()<.90:return {'coverage':float(ok.mean())}
        v=u[k[ok]]
        return dict(coverage=float(ok.mean()),speed=float(np.mean(np.linalg.norm(v,axis=1))),
                    qratio=float(np.mean(np.sum(v**2,axis=1))/speed**2),x_mm=tail['tailX']-82)
    deficit = np.linalg.norm(u,axis=1)
    rgb = [tuple(c) for c in _colors(deficit,_CWAKE).tolist()]
    # Equal horizontal and vertical pixel scales. Solid interiors remain clear.
    scale = width/2.12
    xx,zz = -.63,.190
    ss = 2
    pixels = np.rint((xy-[xx,zz])*[ss*scale,-ss*scale]).astype(np.int32).ravel().tolist()
    pic = Image.new('RGB',(width*ss,height*ss),'#e6ebf0')
    pen = ImageDraw.Draw(pic)
    for i,(a,b) in enumerate(zip(first,bounds[1:])):
        if b-a>=3:
            pen.polygon(pixels[2*a:2*b],fill=rgb[i])
    return pic.resize((width,height),Image.Resampling.LANCZOS),len(first)


def _wake(m,case,speed,step,caption,icon,params):
    velocity = field(case/'U',3)
    _require(len(velocity)==m.n_cells,'wrong velocity field length')
    planes = (.001,params['boom']*.001,params['span']*.000455)
    cuts = _intersections(m,planes)
    image,draw = _header_image(1458,'Wake sections',caption,speed,step)
    counts = []
    # Cut markers use the true projected half-span silhouette, mirrored and rotated nose-left.
    stamp = Image.new('L',(860,680))
    stamp.paste(icon,(430,0))
    stamp.paste(ImageOps.mirror(icon),(0,0))
    stamp = stamp.transpose(Image.Transpose.ROTATE_90).resize((151,191),Image.Resampling.LANCZOS)
    for i,(plane,points,label) in enumerate(zip(planes,cuts,('Pod and tail','Boom and fin','Wingtip'))):
        y = 146+369*i
        view,n = _section(points,velocity,speed,1500,338)
        counts.append(n)
        image.paste(view,(289,y))
        image.paste('#627b92',(67,y+77,218,y+268),stamp)
        cy = y+172-round(plane*400*191/860)
        draw.line((51,cy,234,cy),width=3,fill=_ACCENT)
        _text(draw,142,y+40,label,22,_TEXT,True,'mm')
        _text(draw,142,y+300,f'y = {round(plane*1000)} mm',21,_ACCENT,False,'mm')
        draw.line((52,y+354,_W-52,y+354),fill=_LINE,width=2)
    _text(draw,52,1293,'Local speed   (m/s)',23,_TEXT,True)
    _text(draw,_W-52,1293,'Flow to the right   /   White marks solid sections   /   15 m/s free stream',21,_MUTED,False,'rm')
    _bar(image,draw,1345,_CWAKE,(3,6,9,12,15,18,21),'Slower','Faster')
    station=(params['tailX']-82)*.001
    tail=_section(_intersections(m,[station],0)[0],velocity,speed,0,0,params)
    return image, dict(tail_sample=tail,slice_y_mm=[round(y*1000) for y in planes],slice_cells=counts,
                       x_extent_mm=[-630,1490],z_extent_mm=[round((.190-338*2.12/1500)*1000,3),190],
                       speed_scale_ms=[3,21])


def render(d,step,speed,out,caption,params,wake=True):
    """Render solver fields without retaining the mesh. Return JSON-safe relative metadata."""
    d,out = Path(d),Path(out)
    _require(np.isfinite(speed) and speed>0 and int(step)==step and step>0,'invalid speed or step')
    step,speed = int(step),float(speed)
    field_dir = d/str(step)
    ctl = d/'system/controlDict'
    if ctl.is_file():
        ref = re.search(r'\bmagUInf\s+([^;\s]+)',ctl.read_text())
        _require(not ref or math.isclose(float(ref[1]), speed), 'speed disagrees with magUInf')
    start = perf_counter()
    mesh = Mesh(d)
    out.mkdir(exist_ok=True,parents=True)
    pressure,icon,details = _pressure(mesh,field_dir,speed,step,caption)
    result = dict(pressure='pressure.webp',wake=None,step=step,speed_m_s=speed,caption=str(caption),
                  n_cells=mesh.n_cells,**details)
    def save(image,name):
        path = out/name
        image.resize((1210,round(1210*image.height/image.width)),Image.Resampling.LANCZOS).save(path,format='WEBP',quality=82,method=2)
        return path.stat().st_size
    result['pressure_bytes'] = save(pressure,result['pressure'])
    result['pressure_seconds'] = round(perf_counter()-start,3)
    if wake:
        tick = perf_counter()
        view,meta = _wake(mesh,field_dir,speed,step,caption,icon,params)
        result.update(wake='wake.webp',wake_bytes=save(view,'wake.webp'),
                      wake_seconds=round(perf_counter()-tick,3),**meta)
    result['total_seconds'] = round(perf_counter()-start,3)
    return result
