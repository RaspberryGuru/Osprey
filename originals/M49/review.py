"""A small offline HTML summary rebuilt as each case finishes."""
from pathlib import Path
from html import escape
from ledger import CAPS,load
import os
def review(root,rows,gates,designs):
    out=['''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Osprey · GPU pilot</title>
<style>body{max-width:1060px;margin:36px auto;padding:0 20px;font:15px/1.55 system-ui;color:#143347;background:#f5f8fa}small{letter-spacing:2px;color:#10796f;font-weight:bold}h1{margin:5px 0}h2{font-size:18px;margin-top:30px}table{border-collapse:collapse;width:100%;font-size:14px;background:white}td,th{padding:10px;text-align:right;border-bottom:1px solid #dee8ee;font-variant-numeric:tabular-nums}th{background:#173c53;color:white}th:first-child,td:first-child{text-align:left}div{overflow-x:auto}strong{color:#097566}svg{background:white;width:100%;min-width:580px}article{border-left:4px solid #159687;padding:4px 20px;background:white}</style>
<small>OSPREY  /  100 CU PILOT</small><h1>Calibration and wing screening</h1>
<p>14 m/s · 1 s per case · final 0.4 s averages · symmetric, unpowered flight model</p>''']
    book=load(root/'budget.json')
    out.append(f"<article>Ledger estimate at last write <b>{sum(book['spent'].values())+book['adjustment']:.2f} / 100 CU</b> · 5 CU reserve. Check the actual Colab balance.</article>")
    out.append('<h2>Stages</h2><div><table><tr><th>Stage</th><th>Estimated CU</th><th>Allocation</th><th>Prerequisites</th></tr>')
    for s,v in CAPS.items():
        out.append(f"<tr><td>{s}</td><td>{book['spent'][s]:.2f}</td><td>{v:g}</td><td>{escape(gates[s])}</td></tr>")
    out.append('</table></div><h2>Completed cases</h2><div><table><tr><th>Case</th><th>AoA °</th><th>Drag N</th><th>Lift N</th><th>Cm</th><th>Drag error</th><th>Lift error</th><th>Windows</th><th>Seconds</th></tr>')
    for r in rows:
        ref=designs[r['name']]
        err=[f"{100*(r[k]/ref[k]-1):+.1f}%" if k in ref else '—' for k in ('D','L')]
        out.append(f"<tr><td>{escape(r['case'])}</td><td>{ref['angle']:.3f}</td><td>{r['D']:.3f}</td><td>{r['L']:.3f}</td><td>{r['Cm']:+.4f}</td><td>{err[0]}</td><td>{err[1]}</td><td>{'pass' if r['stable'] else 'fail'}</td><td>{r['elapsed_s']:.1f}</td></tr>")
    out.append('</table></div><p>Pitch is about (0.079, 0, −0.052) m. Raw files retain z = 0. Errors are relative to the OpenFOAM pilot. Windows compare the last two 0.2 s intervals. A pass does not establish mesh or time independence.</p>')
    for i,r in enumerate(rows):
        out.append(f"<h2>{escape(r['case'])} · force history</h2><div><svg viewBox='0 0 900 178'>")
        for j,col in enumerate(['#c75c28','#167873']):
            h=r['history'];n=max(1,len(h)//700)
            pts=[(v[0],v[1+j]) for v in h[::n] if v[0]>=.05]
            lo=min(y for x,y in pts);hi=max(y for x,y in pts);span=max(hi-lo,.01)
            xoff=24+j*450
            coords=' '.join(f'{xoff+x*400:.1f},{137-90*(y-lo)/span:.1f}' for x,y in pts)
            out.append(f"<rect x='{xoff+240}' y='36' width='160' height='110' fill='#eef6f5'/><text x='{xoff}' y='25'>{['Drag','Lift'][j]} · {lo:.2f} to {hi:.2f} N</text><polyline points='{coords}' fill='none' stroke='{col}' stroke-width='1.5'/><text x='{xoff}' y='166'>0.05 s</text><text x='{xoff+240}' y='166'>0.6 s</text><text x='{xoff+375}' y='166'>1 s</text>")
        out.append('</svg></div>')
    out.append('<p>Stair-step walls and the different turbulence model can readily obscure the small differences between candidates. Check sensitivity and trim before making a design change.</p>')
    f=root/'review.partial';f.write_text(''.join(out));os.replace(f,root/'review.html')
