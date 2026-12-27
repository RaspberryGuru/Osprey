"""A fixed CAD and a common refinement recipe. N sets the background grid."""
from pathlib import Path
import sys,subprocess,csv,math
N=int(sys.argv[1]);name='native'+str(N);root=Path(name)
assert not root.exists()
subprocess.run([sys.executable,'base.py','native',str(N),'8'],check=True)
regions=[
 ('seed',(-.65,-.1,-.42),(1.08,1.04,.42),2),
 ('centre',(-.54,-.01,-.22),(.49,.12,.045),5),
 ('saddle',(-.24,.05,-.105),(.365,.163,.04),6),
 ('hullWake',(.32,-.01,-.14),(.83,.145,.055),4),
 ('wing',(-.015,.13,-.03),(.28,.92,.055),5),
 ('tipWake',(.174,.75,-.05),(1.05,.98,.19),4),
 ('tailWake',(.85,-.02,-.049),(1.14,.355,.067),5),
 ('tail',(.736,-.01,-.029),(.858,.325,-.005),7),
 ('fin',(.73,.304,-.008),(.894,.326,.139),7),
 ('rear',(.497,-.01,-.034),(.581,.343,.056),6),
 ('bar',(.512,-.01,-.034),(.55,.342,-.002),7),
 ('blade',(.514,-.01,.034),(.55,.135,.052),7),
 ('engine',(-.247,.442,-.01),(.12,.51,.06),6),
 ('boom',(.08,.295,-.038),(.814,.336,.001),6),
 ('leading',(-.013,.202,-.012),(.032,.78,.014),7),
 ('trailing',(.2,.19,-.007),(.266,.781,.015),7),
 ('edge',(.004,.282,-.006),(.024,.78,.005),8),
 ('tip',(.008,.772,-.009),(.237,.907,.058),7)]
# Cross-sections of the analytical trailing edge, with level 8 locally.
for j in range(7):
 y=.236+.078*j
 x=.260-.0583333*(y+.039)
 regions.append(('te'+str(j),(x-.011,y,-.002),(x+.009,y+.082,.010),8))
for r in csv.DictReader(open('marks.csv')):
 key=r['key']
 if not key.startswith(('shoulder','tip','support','tail')):continue
 centre=[float(r[k]) for k in ('x_m','y_m','z_m')]
 dr=[.014,.019,.012]
 if key.startswith('shoulder') and float(r['abs_dCp'])<1:dr=[.024,.024,.018]
 lev=7 if dr[0]>.02 else 8
 regions.append((key,[x-h for x,h in zip(centre,dr)],[x+h for x,h in zip(centre,dr)],lev))
def vec(v):return '('+' '.join(f'{x:.8f}' for x in v)+')'
p=root/'system/snappyHexMeshDict';s=p.read_text()
a=''.join(f'{id} {{type searchableBox; min {vec(lo)}; max {vec(hi)};}}\n' for id,lo,hi,k in regions)
b=''.join(f'{id} {{mode inside; levels ((1e15 {k}));}}\n' for id,lo,hi,k in regions)
s=s[:s.index('tail {type')]+a+s[s.index('}\ncastellatedMeshControls'):]
s=s[:s.index('tail {mode')]+b+s[s.index('} locationInMesh'):]
for x,y in [('level (5 5)','level (6 6)'),('nCellsBetweenLevels 3','nCellsBetweenLevels 2'),('nSurfaceLayers 5','nSurfaceLayers 4'),('expansionRatio 1.20','expansionRatio 1.15'),('finalLayerThickness 0.4','finalLayerThickness 0.38'),('minThickness 0.12','minThickness 0.19'),('featureAngle 70','featureAngle 55'),('nLayerIter 25','nLayerIter 30'),('maxFaceThicknessRatio 0.5','maxFaceThicknessRatio 0.42'),('maxThicknessToMedialRatio 0.35','maxThicknessToMedialRatio 0.28'),('nBufferCellsNoExtrude 0','nBufferCellsNoExtrude 1'),('maxBoundarySkewness 3.5','minDeterminant 0.002; minFaceWeight 0.06; maxBoundarySkewness 3.1'),('maxInternalSkewness 3.5','maxInternalSkewness 3.1')]:s=s.replace(x,y)
p.write_text(s)
p=root/'system/controlDict';p.write_text(p.read_text().replace('writeInterval 80','writeInterval 40').replace('runTimeModifiable false','runTimeModifiable true'))
if N>=14:
 p=root/'system/snappyHexMeshDict'
 p.write_text(p.read_text().replace('maxGlobalCells 3000000','maxGlobalCells 6000000').replace('maxLocalCells 2000000','maxLocalCells 6000000'))
if N>=10:
 p=root/'system/controlDict'
 p.write_text(p.read_text().replace('endTime 160;', 'endTime 240;').replace('purgeWrite 2;', 'purgeWrite 3;'))
