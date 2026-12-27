"""Disk-only status page for the active M5.5 jobs. Does not control a solver."""
from pathlib import Path
from datetime import datetime,timezone
import re,sys,time
import numpy as np
from metrics import history
labels={'native6':'A07 · N6','native8':'A07 · N8','native10':'A07 · N10','native12':'A07 · N12','native14':'A07 · N14','flow6':'Limited · N6, 1 ms','flow8':'Limited · N8, 1 ms','refine6':'Limited · N6, 0.5 ms','half':'Legacy · 1 ms','quarter':'Legacy · 0.5 ms','old':'M5.4 · 2 ms','curve':'2° candidate · N6','curve8':'2° candidate · N8','curve10':'2° candidate · N10','curve12':'2° candidate · N12'}
def line(d):
 p=Path(d);a=labels.get(d,d)
 if not (p/'forces.log').exists():
    if not (p/'mesh.log').exists():return ''
    s=(p/'mesh.log').read_text()
    last=re.findall('Layer addition iteration (\\d+)',s)
    return f'<tr><th>{a}</th><td colspan="5">Building mesh'+(' · layer iteration '+last[-1] if last else '')+'</td></tr>'
 s=(p/'forces.log').read_text()
 finished='\nEnd' in s
 failed='Caught signal' in s or 'FOAM FATAL' in s
 try:v=history(p,False)
 except Exception:return '<tr><th>'+a+'</th><td colspan=5>'+('Stopped' if failed else 'Starting')+'</td></tr>'
 step=v[0,0];n=len(v);last=v[-1,0]
 total=float(re.search(r'endTime ([0-9.]+);',(p/'system/controlDict').read_text())[1]) if d!='old' else 1
 count=round(total/step)
 w=20 if step==1 else round(.2/step)
 if n>=2*w:
    recent=v[-w:,1:].mean(0);older=v[-2*w:-w,1:].mean(0)
    shift=np.abs(recent-older)/np.r_[np.abs(recent[:2])*.01,1]
    local=re.findall('sum local = ([^,]+)',s)
    ok=all(shift<[1,1,.002]) and bool(local) and float(local[-1])<1e-4
    test='Within limits' if ok else 'Outside limits'
    c='pass' if ok else 'hold'
    values=recent if step==1 else v[-2*w:,1:].mean(0)
    loads='<td>%.2f</td><td>%.2f</td><td>%+.4f</td>'%(values[1],values[0],values[2])
 else:loads='<td colspan=3>Gathering samples</td>';test='Pending';c=''
 st='Stopped' if failed else ('Complete' if finished else 'Running')
 return f'<tr><th>{a}</th><td><progress value="{n}" max="{count}"></progress><br>{st} · {n:,} / {count:,}</td>{loads}<td class="{c}">{test}</td></tr>'
def update():
 t=datetime.now(timezone.utc).strftime('%d %b %Y · %H:%M UTC')
 doc='''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>A07 • Simulation status</title><style>body{background:#f1f5f6;font:15px/1.45 system-ui;color:#153850;margin:0}main{max-width:990px;margin:auto;background:white;padding:3vw;min-height:100vh}h1{margin:6px 0}h2{font-size:18px;margin-top:28px}b,.pass{color:#007775}.hold{color:#985108}p{max-width:86ch}div{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:6px 12px;text-align:right;border-bottom:1px solid #dae6eb}th{text-align:left}tr:first-child{background:#e4eff3}progress{height:9px;accent-color:#087d82;width:155px}small{color:#567282}aside{background:#fff3db;padding:15px}</style><main><b>OSPREY &nbsp; / &nbsp; M5.5</b><h1>Simulation status</h1><small>Snapshot · '''+t+''' · Reopen the workspace file for the latest saved data.</small><p>Symmetric airframe · 14 m/s · Forces in newtons. Running values are provisional. Progress shows solver iterations or physical time steps.</p><aside>Drift checks compare adjacent windows in a single run. Mesh agreement requires separate comparisons of lift, drag and pitch between resolutions.</aside>'''
 for title,ids in [('Cambered wing · 2° fuselage angle',['curve','curve8','curve10','curve12','matched10']),('A07 · 8° · steady upwind',['native6','native8','native10','native12','native14']),('A07 · 8° · one-second transients',['old','half','quarter','flow6','refine6','flow8']),('A07 · 8° · limited momentum scheme',['limited6','limited8','limited10','limited12','limited14'])]:
    doc+='<h2>'+title+'</h2><div><table><tr><th>Case</th><td>Progress</td><td>Lift N</td><td>Drag N</td><td>Pitch Cₘ</td><td>Drift check</td></tr>'+''.join(line(i) for i in ids)+'</table></div>'
 doc+='<p>Steady loads average 20 iterations. Transient loads average 0.4 s. Drift compares consecutive 20-iteration or 0.2 s windows using 1% for lift and drag, 0.002 for pitch and 10⁻⁴ for local continuity. The transient odd–even checks are separate.</p></main></html>'
 p=Path('status.new');p.write_text(doc);p.replace('Status.html')
if __name__=='__main__':
 update()
 while len(sys.argv)>1 and not Path('archive.ready').exists():
    time.sleep(60)
    try:update()
    except Exception as e:print(e,flush=True)
