from harness import *
p=Path
sweep=[int(r['rays_blocked_of_187']) for r in csv.DictReader(open('sweep.csv'))]
h=p('../template').read_text().replace('LOCATION',location).replace('PX',str(X)).replace('PZ',str(Z)).replace('SWEEPDATA',json.dumps(sweep)).replace('THREELIB',p('../three.js').read_text()).replace('MODELJSON',p('mesh.json').read_text()).replace('ROUTESJSON',json.dumps(routes))
p('A04.html').write_text(h)
