import csv
def data(path):return list(csv.DictReader(open(path+'.csv')))
f=data('forces')
p={x['case']:x for x in f}
assert len(p)==18
assert len(data('tail'))==10
with open('RESULTS.md','w') as h:
 def line(x=''):print(x,file=h)
 line('# M4.4 decision | No geometry freeze')
 line()
 line('The fifth mesh invalidated the apparent drag plateau on grids 12–14. The 2% mesh requirement is unmet. No design iteration qualifies toward the two consecutive sub-2% gains. Retain the original and combined airframes as paired test articles. Neither receives endurance or trim credit.')
 line()
 line('## Same incidence, different lift')
 line()
 line('All entries are at 9° and 14 m/s. A check mark means only that the last two force windows passed. These are untrimmed comparisons.')
 line()
 line('| Design | Grid | Cells | End | Drag N | Lift N | Cm | Window |')
 line('|---|---:|---:|---:|---:|---:|---:|:---:|')
 for name in ['Round','Both','Mid','Linear']:
  for n in [8,10,12,14,16]:
   r=p.get(name+'Nine'+str(n))
   if not r:continue
   line('| %s | %s | %s | %s | %.3f | %.3f | %.4f | %s |'%(name,n,r['cells'],r['end'],float(r['drag']),float(r['lift']),float(r['Cm']),'✓' if r['stable']=='True' else 'Failed'))
 line()
 line('Linear is the higher-order baseline diagnostic. The latest two grids for each method give the following relative differences, with the finer value as denominator.')
 line()
 for g in data('gates'):
  line('- %s drag changes by %.2f%%.'%(g['method'],float(g['drag_change_pct'])))
 line()
 line('## Decision evidence')
 line()
 line('Both finalists passed the extended medium-grid 7° and 11° window checks. The earlier 0.29% ranking was based on unsteady endpoints. Neither that comparison nor the partial-drag screen can settle the choice. At grid 14, central tail pressure gave about 1.37 N on Round, compared with 3.79 N on grid 10. Pitch is especially sensitive to this long moment arm. The solver surface is present at both resolutions.')
 line()
 line('The current meshes do not reliably resolve the tail or preserve the force ranking at equal lift and zero pitch moment. The next meaningful test is an independently meshed tail and wake with local resolution sufficient to preserve the thin edges, followed by a matched-lift trim sweep. Verify wall treatment, domain size and time sensitivity before resuming the optimization counter. See README.md for assumptions and reconstruction instructions.')
