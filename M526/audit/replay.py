"""Inject the two captured FP32 fields into the M5.23 first SIMPLE step.
Run with PYTHONPATH set to the M523 source and M526 root. This is offline validation.
"""
from pathlib import Path
import hashlib,json,sys,re
import numpy as np
import bindings,solve,compare,cpu
job,lib,root=map(Path,sys.argv[1:])
meta,raw=cpu.load()
def packed(key):
    offset,length,kind=meta['arrays'][key]
    return np.frombuffer(raw,'<'+kind+'4',length,offset)
def delta(x,y):return float(np.linalg.norm(x.astype(float)-y)/np.linalg.norm(y))
def loads(path,v,log):
    totals=re.findall(r'Total\s*:\s*\(([^)]*)\)',log.read_text())
    assert len(totals)==2
    def read(name):
        folder=path/'postProcessing'/'loads'/'0'
        if len(list(folder.glob(name+'*.dat')))!=1:
            raise ValueError('Ambiguous force trace. Use a fresh case.')
        lines=(path/'postProcessing'/'loads'/'0'/(name+'.dat')).read_text().replace('(',' ').replace(')',' ').splitlines()
        vals=np.loadtxt(lines).reshape(-1,10)
        assert vals[-1,0]==1
        logged=np.fromstring(totals[int(name=='moment')],sep=' ')
        np.testing.assert_allclose(vals[-1,1:4],logged,rtol=1e-9,atol=1e-10)
        return vals[-1,1:4]*2
    fx,_,fz=read('force')
    cs,_,sn=v/np.linalg.norm(v)
    return np.array([cs*fz-sn*fx,cs*fx+sn*fz,read('moment')[1]])
report={'step':1,'fields':'unrelaxed kinematic pressure in m2/s2','loads':['lift_N','drag_N','pitch_Nm'],'sha256':meta['sha256'],'cases':{}}
for key in ('foam','off'):
    x=np.fromfile(root/(key+'.fp32'),'<f4')
    assert np.isfinite(x).all() and x.shape==(meta['levels'][0],)
    case=solve.Simple(bindings.Library(lib),job,wave=True)
    if key=='off':case.src.fill(0)
    rec=report['cases'][key]={'webgpuFieldSHA256':hashlib.sha256(x.tobytes()).hexdigest()}
    def inject(diag,w,b,p,boundary):
        assert not np.any(p)
        for name,vec in [('0w',w),('0g',boundary),(key+'B',b),('0col',case.coupled.levels[0].col)]:
            assert np.array_equal(packed(name),vec),name
        p[:]=x
        return {'source':'WebGPU'}
    case.coupled.solve=inject
    v=solve.uniform(job/'case','U').astype(float)
    values=case.step()['loads']
    rec['hybridLoads']=values[:3]
    rec['continuity']=values[3]
    for prefix in ('','tight-'):
        path=root/(prefix+key)
        other=compare.read_field(path/'1/p')/.3
        log=root/('ref.log' if key=='foam' and not prefix else prefix+key+'.log')
        forces=loads(path,v,log)
        line=re.search(r'GAMG:  Solving for p, Initial residual = 1, Final residual = ([0-9.e+-]+), No Iterations (\d+)',log.read_text())
        rec[prefix.strip('-') or 'original']=dict(openfoamResidual=float(line[1]),openfoamIterations=int(line[2]),pressureRelativeL2=delta(x,other),openfoamLoads=forces.tolist(),hybridMinusOpenfoam=(np.array(values[:3])-forces).tolist())
    print(key,rec,flush=True)
    del case
Path('evidence/replay.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
