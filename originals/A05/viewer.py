from pathlib import Path as P
P('Osprey-A05.html').write_text(P('template.html').read_text().replace('LIB_HERE',P('three.js').read_text()).replace('DATA_HERE',P('mesh.json').read_text()))
