from evaluate import *
from metrics import history,stats_time,save,compare,vec,delta
from checks import quality
from split import distribution
from wall import arr
def lookup(c):
 p=Path(c)
 return (p/'forces.log').exists() and '\nEnd' in (p/'forces.log').read_text() and (p/'wall.npz').exists()
def complete_time(c):
 p=Path(c)
 return (p/'forces.log').exists() and '\nEnd' in (p/'forces.log').read_text()
def coef(r):
 return {'case':r['case'],'D':r['drag_N'],'L':r['lift_N'],'Cm':r['Cm'],'window_pass':r['steady']}
def quick(m):
 return int(tail(r'\bcells:\s+(\d+)',(Path(m)/'check.log').read_text()))
def make():
 cases=[mode+str(i) for mode in ['native','limited'] for i in [6,8,10,12,14]]+['curve','curve8','curve10','matched10']
 ss={c:distribution(c) for c in cases if lookup(c)}
 t={c:stats_time(c) for c in ['old','half','quarter','flow6','refine6','flow8','flow10'] if complete_time(c)}
 save(ss.values() if False else list(ss.values()),'steady.csv')
 save(list(t.values()),'transients.csv')
 trials=[]
 for line in [['native6','native8','native10','native12','native14'],['limited6','limited8','limited10','limited12'],['curve','curve8','curve10'],['old','half','quarter'],['flow6','refine6'],['flow6','flow8','flow10']]:
    for i,j in zip(line,line[1:]):
        if i in ss and j in ss:trials.append(compare(coef(ss[i]),coef(ss[j])))
        if i in t and j in t:trials.append(compare(t[i],t[j]))
 save(trials,'gates.csv')
 audit=[]
 for c in ss:
    p=Path(c)
    if c.startswith('native'):
        q=quality(c)
        y=(p/'yplus.log').read_text()
        audit.append(dict(case=c,cells=quick(c),avg_layers=q[1],weak_cells=q[2],concave=q[3],lowweight=q[4],minimum_weight=q[5],mean_yplus=tail('average = (\\S+)',y),max_yplus=tail('max = ([^,]+), average',y)))
 save(audit,'grids.csv')
 return ss,t,trials,audit
if __name__=='__main__':make()
