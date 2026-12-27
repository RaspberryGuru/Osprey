"""Grade near the A07 root, edges, tip, empennage, motor and downstream flow."""
from pathlib import Path
import sys,math,subprocess
tag,N=sys.argv[1:3];N=int(N)
folder=Path(tag+str(N))
assert not (folder/'constant/polyMesh').exists()
subprocess.run([sys.executable,'base.py',tag,str(N),'8'],check=True)
regions=[
('seed',(-.62,-.1,-.45),(1.01,1.02,.45),2),
('shoulder',(-.25,.048,-.080),(.365,.161,.04),6),
('centre',(-.535,-.005,-.216),(.49,.108,.04),5),
('outboard',(-.008,.132,-.024),(.278,.908,.04),6),
('tip',(.003,.771,-.010),(.242,.912,.060),7),
('leading',(-.014,.207,-.012),(.030,.779,.014),7),
('trailing',(.201,.192,-.006),(.265,.781,.015),7),
('forward',(-.246,.433,-.008),(.133,.519,.064),6),
('boom',(.048,.286,-.041),(.829,.345,.001),6),
('fin',(.731,.301,-.008),(.899,.329,.147),7),
('tail',(.732,-.02,-.034),(.863,.324,-.003),7),
('rear',(.492,-.02,-.037),(.573,.351,.063),6),
('legs',(-.20,.065,-.221),(.20,.10,-.13),6),
('lens',(.025,-.02,-.203),(.115,.069,-.124),6),
('tipWake',(.19,.75,-.04),(1.05,.98,.172),4),
('tailWake',(.853,-.02,-.049),(1.14,.355,.067),5),
('feed',(.212,-.02,-.06),(.75,.36,.088),4)]
if len(sys.argv)>3 and sys.argv[3]=='edge':
 regions+=[('edgeLE',(.002,.28,-.006),(.023,.79,.006),8),('edgeTE',(.208,.29,-.001),(.251,.78,.009),8)]
if tag.startswith("adapt"):
 import json
 regions+=json.loads(Path("zones.json").read_text())
def vec(p):return '('+' '.join(map(str,p))+')'
zones=''.join(f'{n} {{type searchableBox; min {vec(lo)}; max {vec(hi)};}}\n' for n,lo,hi,l in regions)
cuts=''.join(f'{n} {{mode inside; levels ((1e15 {l}));}}\n' for n,lo,hi,l in regions)
d=folder/'system'
p=d/'snappyHexMeshDict'
s=p.read_text()
s=s[:s.index('tail {type')]+zones+s[s.index('}\ncastellatedMeshControls'):]
s=s[:s.index('tail {mode')]+cuts+s[s.index('} locationInMesh'):]
s=s.replace('nCellsBetweenLevels 3','nCellsBetweenLevels 2').replace('nSurfaceLayers 5','nSurfaceLayers 5').replace('maxGlobalCells 3000000','maxGlobalCells 3600000').replace('nLayerIter 25','nLayerIter 18')
p.write_text(s)
p=d/'controlDict';p.write_text(p.read_text().replace('endTime 160','endTime 160').replace('writeInterval 80','writeInterval 40').replace('runTimeModifiable false','runTimeModifiable true'))
if tag.startswith("wide"):
 p=d/'blockMeshDict'
 s=p.read_text().replace('scale 1;','scale 2;').replace(f'({3*N} {N} {2*N})',f'({6*N} {2*N} {4*N})')
 p.write_text(s)
