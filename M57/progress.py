"""Small live display for the benchmark. The solver and the result parser do not depend on it."""
from html import escape

def duration(seconds):
    n=max(0,round(seconds))
    return (f'{n//3600} h {(n%3600)//60:02d} min' if n>=3600 else
            f'{n//60} min {n%60:02d} s' if n>=60 else f'{n} s')

def progress_trace(text,offset):
    # Time is announced at the START of a step. Count only complete force triples.
    text=text.rpartition('\n')[0]
    samples=[]
    blocks=re.split(r'^Time = (\d+)\s*$',text,flags=re.M)
    for i in range(1,len(blocks),2):
        step=int(blocks[i])
        if step!=offset+len(samples)+1 or step>offset+80:break
        values=dict(re.findall(r'^\s*(Cd|Cl|CmPitch)\s*:\s*(\S+)\s+\(pressure:.*\)\s*$',blocks[i+1],re.M))
        if len(values)!=3:break
        try:d,l,m=(float(values[k]) for k in ('Cd','Cl','CmPitch'))
        except ValueError:break
        if not all(map(math.isfinite,[d,l,m])):break
        samples.append([step,d*47.78676,l*47.78676,m])
    return samples

def hold_reasons(row):
    why=[]
    if not row['window']:why.append('drift or continuity')
    for key,delta,tol in zip(('drag','lift','pitch'),row['delta_pct_pct_Cm'],(.1,.1,.0001)):
        if abs(delta)>=tol:why.append(key)
    return ', '.join(why)

def bar(title,value,limit,color):
    pct=value*100/limit
    return f'''<div style="display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap">
    <b>{title}</b><span>{value} / {limit} &nbsp; · &nbsp; {pct:.0f}%</span></div>
    <div role="progressbar" aria-label="{title}" aria-valuenow="{value}" aria-valuemax="{limit}" style="margin:5px 0 13px;background:#dce6ec;height:8px;border-radius:5px">
    <div style="height:100%;width:{pct:.3f}%;background:{color};border-radius:5px"></div></div>'''

def spark(samples,reference):
    if len(samples)<2:return '<div style="height:50px"></div>'
    low=min(min(samples),reference)
    high=max(max(samples),reference)
    def y(v):return 25 if low==high else 45-40*(v-low)/(high-low)
    p=' '.join(f'{i*200/(len(samples)-1):.2f},{y(v):.2f}' for i,v in enumerate(samples))
    return f'''<svg viewBox="0 0 200 50" width="100%" height="50" preserveAspectRatio="none" aria-hidden="true">
    <path d="M0 {y(reference):.2f} h200" stroke="#7b899b" stroke-dasharray="4 3" fill="none"/>
    <polyline fill="none" stroke="#008374" stroke-width="1.8" stroke-linejoin="round" points="{p}"/></svg>'''

def compact_table(headers,rows):
    def cells(vals,head=False):
        st='padding:6px 9px;text-align:left;white-space:nowrap;border-bottom:1px solid #dce6ec;background:'
        return '<tr>'+''.join(f'<td style="{st}{"#eaf0f5" if head else "#ffffff"};color:{"#964009" if str(v).startswith("HOLD") else "#19344b"};font-weight:{600 if head else 400}">{escape(str(v))}</td>' for v in vals)+'</tr>'
    return ('<div style="overflow:auto"><table style="border-collapse:collapse;width:100%;font:12px system-ui;font-variant-numeric:tabular-nums">'
            +cells(headers,True)+''.join(cells(r) for r in rows)+'</table></div>')

class LiveProgress:
    def __init__(self,plan,source,rows,gpu):
        self.plan,self.source,self.rows,self.gpu=plan,source,rows,gpu
        self.case=None
        self.samples=[]
        self.restored=set()
        self.message='Preparing solver'
        self.warnings=[]
        self.final=None
        self.rich=False
        if DISPLAY_MODE=='live':
            try:
                from IPython import get_ipython
                from IPython.display import display, HTML, clear_output
                if get_ipython() is not None:
                    self.output=lambda view:(clear_output(wait=True),display(HTML(view)))
                    self.rich=True
            except ImportError:pass

    def show(self,message=None,*,warn=False):
        if message is not None:self.message=message
        if warn:self.warnings.append(self.message)
        if self.rich:
            try:
                self.output(self.render())
                return
            except Exception:
                self.rich=False
                print('Live display unavailable. Continuing with text progress.')
        if message is not None:print(message,'·',clock_text(),flush=True)

    def begin(self,case):
        self.case=case
        self.samples=[]
        self.case_num=len(self.rows)+1
        self.began=time.monotonic()
        self.show(f"Case {len(self.rows)+1}/{len(self.plan)} · {self.label()} · Checking for a saved result")

    def label(self):
        c=self.case
        who='A07 baseline' if c['geometry']=='A07' else 'Candidate '+self.plan[1]['id'][:7]
        cells='338,522' if c['n']==6 else '864,685'
        return f"{who}  ·  N{c['n']} ({cells} cells)  ·  Angle of attack {c['alpha']}°  ·  Elevator {c['e']}°"

    def tick(self,path,offset):
        try:
            trace=progress_trace(path.read_text(errors='replace'),offset)
            if len(trace)+offset>len(self.samples):
                self.samples=self.samples[:offset]+trace
        except (OSError,ValueError):pass
        n=len(self.samples)
        self.show(f'Solving · {n}/160 iterations completed' if n>offset else f'Starting iterations {offset+1}–{offset+80}')

    def eta(self):
        if self.final:return ''
        remaining_cases=self.plan[len(self.rows):]
        if not remaining_cases:return 'Finishing report'
        seconds=0
        for i,c in enumerate(remaining_cases):
            times=[r['wall_s'] for r in self.rows if r['n']==c['n']]
            if not times:return 'ETA pending timings for both grids'
            fraction=1.
            if not i and c is self.case:fraction-=len(self.samples)/160
            seconds+=float(np.median(times))*fraction
        return 'About '+duration(seconds)+' left'

    def finish_case(self,r,restored):
        if restored:self.restored.add(r['id'])
        desc='Restored' if restored else 'Saved'
        why=hold_reasons(r)
        msg=f'{desc} {len(self.rows)}/{len(self.plan)} · '+('HOLD · '+why if why else 'Within case tolerances')
        if not self.rich:
            d,l,m=r['mean']
            msg+=f" · drag {d:.5f} N · lift {l:.5f} N · Cm {m:+.6f} · {r['wall_s']:.1f} s"
        self.show(msg)

    def render(self):
        parts=[f'''<section style="font:14px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums;color:#19344b;background:#f6f9fb;border:1px solid #d5e1e9;border-radius:12px;max-width:1000px;overflow-wrap:anywhere">
        <div style="background:#122d43;color:#ffffff;padding:13px 18px;border-radius:11px 11px 0 0">
        <div style="display:flex;gap:7px;flex-wrap:wrap;justify-content:space-between;align-items:center">
        <b style="letter-spacing:1.7px;color:#88e8d4">OSPREY &nbsp; / &nbsp; M5.7</b>
        <span>{escape(self.gpu)} &nbsp; · &nbsp; FP64</span></div>
        <div style="margin-top:5px;font-size:13px">{escape(self.source.split(' · /')[0])} &nbsp; · &nbsp; {escape(clock_text())}</div></div>
        <div style="padding:14px 18px">''',bar('Benchmark cases saved',len(self.rows),len(self.plan),'#007767')]
        if self.case and not self.final:
            finished=self.rows and self.case['id']==self.rows[-1]['id']
            elapsed=duration(time.monotonic()-self.began)
            parts.append(f'<b>Case {self.case_num} of {len(self.plan)} &nbsp; · &nbsp; {escape(self.label())}</b><div style="color:#445e70;margin:4px 0 10px">{escape(self.message)} &nbsp; · &nbsp; {elapsed} this case &nbsp; · &nbsp; {self.eta()}</div>')
            parts.append(bar('Solver iterations',160 if finished else len(self.samples),160,'#29649c'))
            if self.samples:
                values=np.asarray(self.samples[-40:])[:,1:]
                points=self.rows[-1]['mean'] if finished else values[-1]
                caption='Final mean over iterations 141–160' if finished else 'Latest sample · provisional'
                parts.append('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(154px,1fr));gap:8px">')
                for j,(label,unit,fmt) in enumerate([('Drag',' N','.4f'),('Lift',' N','.4f'),('Pitch coefficient','','+.6f')]):
                    ref=self.case['ref'][j]
                    parts.append(f'''<div style="padding:9px 12px;background:#fff;border:1px solid #dae5ed;border-radius:7px">
                    {label}<div style="font-size:20px;font-weight:650">{points[j]:{fmt}}{unit}</div>
                    {spark(values[:,j],ref)}<div style="color:#476071;font-size:12px">OpenFOAM {ref:{fmt}}{unit}</div></div>''')
                parts.append(f'</div><p style="font-size:12px;color:#426176;margin:6px 0">{caption} · Traces show iterations {len(self.samples)-len(values)+1}–{len(self.samples)} · Dashed lines show OpenFOAM means</p>')
        else:
            parts.append('<b>'+escape(self.message)+'</b>')
            if self.final and self.case and len(self.rows)<self.case_num:
                parts.append(f'<p>Case {self.case_num} · {escape(self.label())} · Incomplete. This case starts over on resume.</p>')
        if self.warnings:
            parts.append('<p style="color:#8a3a0e">'+escape(self.warnings[-1][:260])+'</p>')
        if self.rows:
            bad=sum(bool(hold_reasons(r)) for r in self.rows)
            parts.append(f'<div style="margin:12px 0 6px"><b>Completed cases</b> &nbsp; {len(self.rows)-bad} within tolerance · {bad} on hold · {len(self.restored)} restored</div>')
            results=[]
            for r in reversed(self.rows):
                why=hold_reasons(r)
                d,l,m=r['mean']
                results.append([('A07' if r['geometry']=='A07' else 'Candidate')+' · '+r['id'][:7],f"N{r['n']}",f"{r['alpha']}° / {r['e']}°",f'{d:.4f}',f'{l:.4f}',f'{m:+.6f}',
                                'Restored' if r['id'] in self.restored else duration(r['wall_s']),'HOLD · '+why if why else 'OK'])
            parts.append(compact_table(['Design · case','Grid','AoA / elevator','Drag (N)','Lift (N)','Cm','Time','Check'],results))
        if self.final:
            parts.append('<p><b>'+escape(self.final['status'])+'</b></p>')
            timing=self.final['timing']
            if timing:
                parts.append('<p>Projected 37 cases &nbsp; <b>%.1f min</b> vs 187.8 min on Colab CPU · <b>%.2f×</b> estimated speedup before setup</p>'%(timing['projected_case_minutes'],timing['estimated_speed_ratio']))
            if self.final['checks']:
                parts.append(compact_table(['Comparison','Vela','OpenFOAM','Check'],[[c['quantity'],f"{c['Vela']:.7f}" if 'Vela' in c else '—',f"{c['OpenFOAM']:.7f}" if 'OpenFOAM' in c else '—','OK' if c['ok'] else 'HOLD'] for c in self.final['checks']]))
        notes=list(dict.fromkeys(line for r in self.rows for line in r['notices']))
        if notes:
            parts.append('<details style="margin-top:10px"><summary style="cursor:pointer;color:#7f4305">Solver notices · '+str(len(notes))+' distinct messages</summary>'+''.join('<p>'+escape(s)+'</p>' for s in notes)+'</details>')
        return ''.join(parts)+'</div></section>'
