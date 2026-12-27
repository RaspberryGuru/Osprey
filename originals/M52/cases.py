from flow import *
from ledger import store,load,Pause,Meter
REF=load(ROOT/'controls.json')
JOBS={'air2':(2,6,'A07'),'air3':(3,6,'A07'),'fine':(2,3,'A07'),'control':(2,3,'C2')}
FIRST=('air2','air3','fine')
def prepare(name):
    factor,mm,case=JOBS[name]
    gs=levels(factor,mm)
    body(gs[-1],REF[case]['p'])
    interfaces(gs)
    meta=plan(gs)
    meta['digest']=fingerprint(name,gs)
    return gs,meta
def fingerprint(name,gs):
    h=hashlib.sha256(name.encode())
    for f in ('grid.py','air.cu','flow.py','controls.json','surface.npz','cases.py'):
        h.update((ROOT/f).read_bytes())
    for g in gs:
        for a in [g.live,g.solid,g.ghost,g.wall,g.work]:h.update(a.tobytes())
        h.update(np.round(g.q,8).tobytes())
    return h.hexdigest()
def preflight():
    for key in JOBS:
        gs,summary=prepare(key)
        print(key,'•',summary['vram_GB'],'GB GPU incl. margin •',summary['snapshot_GB'],'GB per snapshot',
              '•',sum(len(g.active) for g in gs),'active cells',flush=True)
        del gs
    ops=Ops();smoke(ops)
    print('CPU preflight passed.')
