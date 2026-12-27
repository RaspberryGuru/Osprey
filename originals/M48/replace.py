import json
from pathlib import Path
from setup import prepare
s=json.loads(Path('selection.json').read_text())
assert s['C3']==json.loads(Path('rejected/selection.json').read_text())['C3']
for n in ('C1','C2'):
 c=s[n]
 prepare(n+'F',c['angle']-.2,c['p'],cache='cacheFine',cycles=120)
