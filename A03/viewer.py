from harness import *
p=Path
h=p('template').read_text().replace('THREELIB',p('three.js').read_text()).replace('MODELJSON',p('mesh.json').read_text()).replace('ROUTESJSON',json.dumps(routes))
p('A03.html').write_text(h)
