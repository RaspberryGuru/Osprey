import json
from pathlib import Path
from setup import prepare
plans={'B':dict(angle=8,p=None),**json.loads(Path('selection.json').read_text())}
for n,c in plans.items():
 prepare(n+'F',c['angle']-.2,c['p'],cache='cacheFine',cycles=120)
