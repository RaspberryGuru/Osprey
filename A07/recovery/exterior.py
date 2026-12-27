"""Reconstructed A07 sealed aero geometry. CadQuery 2.8, mm, aerodynamic origin.
This is a recovery implementation from the A07 loft and hardware definitions.
Run in an empty directory. Check shape validity, solids, dimensions and volume.
"""
from pathlib import Path
from math import pi, tan, sin, cos, atan, sqrt, radians
import numpy as np
import cadquery as cq

# x, half breadth, crown and keel in the assembly frame
STATIONS = [
    (-519,1,-111,-113), (-515,10,-102,-122), (-500,22,-90,-134),
    (-460,39,-75,-150), (-400,57,-58,-166), (-315,74,-43,-180),
    (-210,86,-34,-188), (-75,92,-30,-191), (65,92,-29,-191),
    (180,90,-31,-189), (262,86,-36,-182), (312,81,-45,-174),
    (369,67,-58,-159), (424,44,-75,-138), (464,19,-92,-118),
    (477,5,-101,-109),
]
SPANS = [[0,16,32,48,64,80,96,112,128,144,160,176,192,208,224,240,256,272,289,310],
         [310,442,610,730,774], [774,795,815,833], [833,845,860,870,882,893,900]]
SHIFT = (0,0,60)


def cross(x, width, top, bottom):
    edges = []
    for j in range(4):
        pts = []
        for t in np.linspace(pi*j/2, pi*(j+1)/2, 19):
            u,v = cos(t),sin(t)
            f = (abs(u)**2.85 + abs(v)**2.85)**(-1/2.85)
            pts.append(cq.Vector(x,width*u*f,(top+bottom)/2+(top-bottom)/2*v*f))
        edges.append(cq.Edge.makeSpline(pts))
    return cq.Wire.assembleEdges(edges)


def section(y):
    b = abs(y)
    k = (1-min(1,b/290)**2)**4
    l = max(0,(b-774)/126)
    c = 260-70*b/900
    start = 65-c/4-320*k+118*l**3
    end = 65+3*c/4+135*k-28*l**4
    edges = []
    for side in (1,-1):
        pts = []
        for t in np.linspace(0,pi,48):
            x = (1-cos(t))/2
            p = .4 if x < .4 else .6
            m = .02*(1-((x-.4)/p)**2)
            theta = atan(.04*(.4-x)/p**2)
            h = side*.6*(.2969*sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
            X = start+(end-start)*(x-h*sin(theta))
            z = c*(m+h*cos(theta))*(1-.68*l**4)+40*l**2.35+(X-65)*tan(radians(2*b/900))
            z += k*(-55*(1-x)**3-59*x**4+(12 if side>0 else -54)*sin(pi*x))-60
            pts.append(cq.Vector(X,y,z))
        edges.append(cq.Edge.makeSpline(pts))
    return cq.Wire.assembleEdges(edges)


def box(pos, size, fillet=0):
    w = cq.Workplane().box(*size)
    if fillet:
        w = w.edges().fillet(fillet)
    return w.translate(pos).val()


def rod(a, b, radius):
    v = cq.Vector(*b)-cq.Vector(*a)
    return cq.Solid.makeCylinder(radius,v.Length,cq.Vector(*a),v.normalized())


def hardware():
    # Camera at the belly station. Tilt only the moving optics.
    yield box((74,0,-193),(42,106,6),2).translate(SHIFT)
    yield box((74,30,-206.5),(20,8,33),3).translate(SHIFT)
    yield rod((74,22,-223),(74,36,-223),7).translate(SHIFT)
    for part in [rod((74,-22,-223),(74,22,-223),22),
                 rod((53,0,-223),(45,0,-223),13),
                 rod((45,0,-223),(43,0,-223),10)]:
        yield part.rotate((74,0,-223),(74,1,-223),-45).translate(SHIFT)
    yield rod((530,-315,-18),(530,315,-18),11)
    yield box((530,0,-13),(50,54,26),4)
    yield rod((530,0,0),(530,0,35),18)
    yield rod((530,0,35),(530,0,51),12)
    for y in (-66,66):
        yield box((530,y,43),(18,122,5),2)
    yield box((530,315,-18),(42,35,32),4)
    yield rod((72,315,-18),(808,315,-18),8)
    yield box((134,315,-14),(135,25,25),6)
    for x in (-140,140):
        yield box((x,84,-209),(30,14,108),3).translate(SHIFT)
    yield box((0,84,-260),(378,12,16),5).translate(SHIFT)
    yield box((-10,475,17),(248,32,32),10)
    yield rod((-120,452,30),(-120,498,30),20)
    yield rod((-195,475,30),(-120,475,30),10)
    yield rod((-219,475,30),(-180,475,30),19)
    yield box((800,315,57),(110,9,150),4)
    yield box((871,315,63),(31,9,134),3)
    yield box((787,0,-18),(74,630,9),4)
    yield box((837,0,-18),(26,605,8),3)


def build():
    loft = lambda wires: cq.Solid.makeLoft(wires,False)
    body = loft([cross(*row) for row in STATIONS])
    roots = [loft([section(i*y) for y in SPANS[0]]) for i in (-1,1)]
    hull = body.fuse(*roots).translate(SHIFT)
    wings = [loft([section(y) for y in ys]).translate(SHIFT) for ys in SPANS[1:]]
    for j, part in enumerate([*wings,*hardware()]):
        hull = hull.fuse(part)
        assert hull.isValid(), j
    # Keep 50 mm across the centreline for the surface mesher only.
    hull = hull.intersect(box((0,500,0),(2400,1100,1200)))
    assert hull.isValid() and len(hull.Solids()) == 2
    hull.exportBrep('A07.brep')
    half = hull.intersect(box((0,600,0),(2400,1200,1200)))
    full = half.fuse(half.mirror('XZ'))
    assert full.isValid() and len(full.Solids()) == 3
    assert abs(full.BoundingBox().ylen-1800) < .001
    volume = full.Volume(1e-7)
    print('Full volume in cubic mm', volume)
    assert abs(volume/29679695.258-1) < .001, 'Check against the M5.4 build'
    cq.exporters.export(full,'A07-recovered.step')
    ss = cq.importers.importStep('A07-recovered.step').solids().vals()
    assert len(ss) == 3 and all(s.isValid() for s in ss)


if __name__ == '__main__':
    for output in ('A07.brep','A07-recovered.step'):
        if Path(output).exists():
            raise FileExistsError(output)
    build()
