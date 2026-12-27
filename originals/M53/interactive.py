from cuts import *
import json,csv
def widget():
    rows=list(csv.DictReader(open('sampling.csv')))
    data={str(y):dict(segments=section(y).round(6).tolist(),series=[r for r in rows if r['source']=='stl' and int(r['station_mm'])==y]) for y in [545,600,740,808,871]}
    return """<h3>Inspect the stored cross-sections</h3>
    <small>Geometric sampling only. Choose a span station, grid spacing and view. The points follow the unshifted Cartesian grid. The statistics include 12 vertical offsets. No additional flow solve runs in this viewer.</small>
    <div class="explore"><div class="controls">
    <label>Span station <select id="station"><option>545</option><option selected>600</option><option>740</option><option>808</option><option>871</option></select> mm</label>
    <label>Grid <select id="step"><option>6</option><option>3</option><option>1.5</option><option>0.75</option><option>0.375</option><option>0.1875</option><option>0.1</option></select> mm</label>
    <label>View <select id="where"><option>Leading edge</option><option>Trailing edge</option><option>Whole section</option></select></label></div>
    <canvas id="plot" width="1600" height="500" style="width:100%" aria-label="Wing cut with solid and fluid cell centres"></canvas>
    <div id="numbers" aria-live="polite"></div>
    </div>
    <small>Orange dots are solid nodes. Blue dots are fluid. The teal line marks the stored surface. Red vertical strokes mark links with both endpoints in fluid that cross the material. For clarity, dense point patterns are omitted in the whole-section view. Open columns count columns with a skipped vertical crossing among all columns intersecting the section.</small>
    <style>.explore{padding:16px;border:1px solid #c1d5d9;border-radius:8px}.controls{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center;font-size:14px;font-weight:600}.controls select{padding:6px;background:white;border:1px solid #a8c1c4;color:#17354b;border-radius:4px;font:inherit}#numbers{font-variant-numeric:tabular-nums;font-size:15px;color:#184c5c}</style>
    <script>
    const geo=GEODATA;
    const el=id=>document.getElementById(id);
    function draw(){
      const g=geo[el('station').value], dx=+el('step').value;
      const metrics=g.series.find(r=>+r.dx_mm===dx), view=el('where').selectedIndex;
      const seg=g.segments, pts=seg.flat().sort((a,b)=>a[0]-b[0]);
      const min=pts[0], max=pts[pts.length-1], width=view===2?Math.max(max[0]-min[0]+16,130):54;
      const scale=1600/width, ox=view===2?(max[0]+min[0])/2:view?max[0]-12:min[0]+12;
      const zz=pts.map(p=>p[1]);
      const oz=view===2?(Math.max(...zz)+Math.min(...zz))/2:view?max[1]:min[1];
      const X=x=>800+(x-ox)*scale,Z=z=>250-(z-oz)*scale;
      const c=el('plot').getContext('2d');
      c.clearRect(0,0,1600,500);
      c.beginPath();
      for(const [a,b] of seg){c.moveTo(X(a[0]),Z(a[1]));c.lineTo(X(b[0]),Z(b[1]));}
      c.lineWidth=3;c.strokeStyle='#007c73';c.stroke();
      for(let k=Math.floor((ox-width/2)/dx);k<=(ox+width/2)/dx;k++){
        const x=(k+.5)*dx, hits=[];
        for(const [[a,b],[p,q]] of seg){
          if((a<=x)!==(p<=x)) hits.push(b+(x-a)*(q-b)/(p-a));
        }
        hits.sort((a,b)=>a-b);
        const solid=z=>hits.filter(v=>v<=z).length%2;
        if(dx*scale>=2.8){
          const r=Math.min(7,dx*scale*.20);
          for(let j=Math.floor((oz-250/scale)/dx);j<=(oz+250/scale)/dx;j++){
            const z=(j+.5)*dx;
            c.fillStyle=solid(z)?'#b64b25':'#829db3';
            c.beginPath();c.arc(X(x),Z(z),r,0,Math.PI*2);c.fill();
          }
        }
        for(const z of hits){
          const a=(Math.floor(z/dx-.5)+.5)*dx;
          if(!solid(a)&&!solid(a+dx)){
            c.beginPath();c.strokeStyle='#cf3040';c.lineWidth=5;
            c.moveTo(X(x),Z(a));c.lineTo(X(x),Z(a+dx));c.stroke();
          }
        }
      }
      el('numbers').textContent=width.toFixed(1)+' mm view width   •   '+(+metrics.cells_depth).toFixed(1)+' cells across vertical extent   •   '+(+metrics.mean_open_pct).toFixed(3)+'% mean open columns   •   '+(+metrics.max_open_pct).toFixed(3)+'% worst';
    }
    for(const id of ['station','step','where']) el(id).onchange=draw;
    draw();
    </script>""".replace('GEODATA',json.dumps(data,separators=(',',':')))
