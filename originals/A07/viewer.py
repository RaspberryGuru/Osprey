from pathlib import Path as P
import json
data=json.loads(P('mesh.json').read_text())
for name,color,group,vertices,faces in json.loads(P('reference.json').read_text()):
    data.append([name,color,'ref_'+group,vertices,faces])
P('Osprey-A07.html').write_text(P('template.html').read_text().replace('LIB_HERE',P('three.js').read_text()).replace('DATA_HERE',json.dumps(data,separators=(',',':'))))
