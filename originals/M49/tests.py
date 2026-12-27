import tempfile,time,math
from pathlib import Path
import numpy as np
from ledger import *
from pilot import *
from cpu_check import cpu_test

class Mock:
    """Deterministic test double for restart wiring only. No CFD metrics are published."""
    def allocate(self,mask,*a):
        self.a=np.empty((19,mask.size),np.float32)
    def launch(self,init): self.a.fill(0)
    def advance(self,n):
        self.a+=n
        return np.array([self.a.flat[0],0.,0.])
    def copy(self,a):return a
    def put(self,a,b):a[:]=b
    def release(self):pass

class TestTime:
    def __init__(self):self.now=0.
    def __call__(self):return self.now

def main():
    cpu_test()
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);clk=TestTime()
        m=Meter(p,'calibration',10.,0.,clock=clk,setup=0.)
        assert abs(m.remaining()-4500.)<1e-8
        clk.now=3600.;m.guard()
        assert abs(m.used()-12)<1e-8
        # Simulate lost session. Next session includes the prior lease.
        n=Meter(p,'calibration',10.,3600.,clock=clk,setup=0.)
        assert abs(n.remaining()-780)<1e-7
        clk.now+=700.
        try:n.guard()
        except Pause:pass
        else:raise AssertionError('Missed stage guard')
        n.finish()
        q=Meter(p,'search',10.,clk.now,extra=94.8,clock=clk,setup=0.)
        try:q.guard()
        except Pause:pass
        else:raise AssertionError('Missed total guard')
        for rate in [0,-1,float('nan'),float('inf')]:
            try:Meter(p,'search',rate,0,clock=clk)
            except ValueError:pass
            else:raise AssertionError(rate)
        a=np.arange(120,dtype=np.float32).reshape(3,-1)
        f=Fields(p/'test','model',a.shape)
        f.save(a,2,[],0.);f.save(a*2,3,[],0.)
        b=np.empty_like(a)
        assert f.restore(b)['step']==3 and np.array_equal(b,2*a)
        (p/'test/slot1.bin').write_bytes(b'bad')
        assert f.restore(b)['step']==2 and np.array_equal(b,a)
        try:Fields(p/'test','changed',a.shape).restore(b)
        except ValueError:pass
        else:raise AssertionError('Wrong geometry accepted')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);clk=TestTime()
        m=Meter(p,'calibration',5.,0,clock=clk,setup=0)
        def tile(v,d):return np.zeros((2,3,4),np.uint8),-.1,0.
        class Cut(Mock):
            def advance(self,n):
                r=super().advance(n)
                if self.a.flat[0]>=64:clk.now=8900
                return r
        j=job('test',.2,.1);d=dict(p=[0]*4,angle=0)
        try:run_case(j,d,p,'same',m,Cut(),tile)
        except Pause:pass
        else:raise AssertionError('expected pause')
        # Restore with a fresh test timer, preserving the case file.
        meter=Meter(p,'search',2.,clk.now,clock=clk,setup=0.)
        r=run_case(j,d,p,'same',meter,Mock(),tile)
        r0=run_case(j,d,p/'other','same',meter,Mock(),tile)
        assert r['history']==r0['history'] and r['history'][-1][0]==1
        assert run_case(j,d,p,'same',meter,None,tile)==r
    # Pure axial force at z=0 gives positive pitch about a point 52 mm below it.
    hist=[[i/20,10.,0.,0.] for i in range(1,21)]
    raw=dict(history=hist,design=dict(angle=0))
    corrected=referenced(raw)
    assert abs(corrected['Cm']-.52/(47.78676*.226815))<1e-10
    assert corrected['L']==0 and corrected['D']==10 and raw['history'][-1][-1]==0
    assert referenced(corrected) is corrected
    raw['design']['angle']=90
    assert abs(referenced(raw)['Cm'])<1e-12
    defs=population()
    assert len(defs)==8 and [defs[k]['index'] for k in ['winner1','winner2','winner3']]==[2713,685,3334]
    assert gates(defs,[])['search']!='open'
    rows=[]
    for stage in ('calibration','resolution','search'):
        assert gates(defs,rows)[stage]=='open'
        for j in plan(stage,defs,rows):
            ref=defs[j[0]]
            rows.append(dict(case=tag(j),name=j[0],dx=j[1],stable=True,D=ref.get('D',10.),L=ref.get('L',37.33),Cm=ref.get('Cm',0.),adjusted=10.))
    assert gates(defs,rows)['validation']=='open'
    rows[0]['D']*=1.5
    assert gates(defs,rows)['search']!='open'
    assert gates(defs,rows)['validation']!='open'
    for dx in [.005,.006,.008]:
        for key in defs: raster(defs[key]['p'],dx)
    print('PASS: 24 masks, stage prerequisites and limits, hard stops, lost-session accounting, integrity fallback and exact split-run recovery.')
if __name__=='__main__':main()
