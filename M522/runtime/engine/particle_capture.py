"""Optional M5.17 gallery hook for fresh powered cruise cases.
Run before the temporary solve directory is released. Never infer motion from RGB images.
"""
import json, tempfile, subprocess, sys, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def capture(job, cid, step, meta):
    model=job/'model.json'
    if json.loads(model.read_text())['id']!=cid:
        raise ValueError('Candidate label differs from model')
    if not meta['half'] or not meta['standard_ok']:
        raise ValueError('Expected a valid cruise half mesh')
    dest=job/'paths.json'
    # Isolate VTK and its native memory allocations from concurrent notebook workers.
    with tempfile.TemporaryDirectory(dir=job) as tmp:
        d=Path(tmp)
        (d/'case').symlink_to((job/'case').resolve(),target_is_directory=True)
        cfg=dict(disk_audit=meta.get('disk_audit',{}),name=cid,full=False,steps=step,mesh_sha=meta['points_sha256'],cells=meta['cells'])
        (d/'spec.json').write_text(json.dumps(cfg))
        p=subprocess.run([sys.executable, str(HERE/'particle_capture.py'),'trace',cid,str(d),str(dest),str(model)],capture_output=True,text=True,timeout=180)
        if p.returncode:raise RuntimeError('Particle extraction failed. '+p.stderr[-260:])
    a=json.loads(dest.read_text())
    if a['u_sha256']!=checksum(job/'case'/str(step)/'U') or a['model_sha256']!=checksum(model) or a['mesh_sha256']!=meta['points_sha256']:
        raise ValueError('Field changed during extraction')
    return dest.read_bytes()

def compact(folder, cid, count):
    # The review can be rebuilt from the retained case payload. Older checkpoints stay readable.
    from store517 import read
    p=folder/'cruise.json.gz'
    if not p.exists():return None
    checkpoint=read(p)
    expected=checkpoint['images'].get('paths.json')
    if expected is None:return None
    target=folder/'paths.json'
    if expected!=checksum(target):raise ValueError('Particle checksum failed')
    raw=json.loads(target.read_text())
    if raw['id']!=cid or raw['mesh_sha256']!=checkpoint['mesh']['points_sha256']:raise ValueError('Particle identity mismatch')
    n=min(8,max(1,220//max(1,count)))
    result=[]
    for g in raw['regions']:
        tracks=g['paths']
        idx=[int((i+.5)*len(tracks)/n) for i in range(n)]
        result.append(dict(id=g['id'],label=g['label'],paths=[tracks[i] for i in idx]))
    return result

if __name__=='__main__':
    import traces
    assert sys.argv[1]=='trace'
    traces.extract(sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]),Path(sys.argv[5]))
