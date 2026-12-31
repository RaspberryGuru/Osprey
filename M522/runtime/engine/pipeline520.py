"""Per-generation diagnostics and private, checked fixed-elevator mesh copies."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import math, threading, time, hashlib, json, shutil
import gpu517

def inventory(pm):
    """Record immutable solver geometry. Diagnostic sets are not solver inputs."""
    files={}
    for k in ('points','faces','owner','neighbour','boundary'):
        with (pm/k).open('rb') as stream:
            files[k]=hashlib.file_digest(stream,'sha256').hexdigest()
    return files

def save_trim(job,base,meta,e,T):
    # Called after the last centre run, field sampling, and image work. Only
    # points/mesh files move. Initial fields, source and solver output never do.
    pm=job/'case/constant/polyMesh'
    if not pm.is_dir():return  # Synthetic test runners may have no OpenFOAM grid.
    hashes=inventory(pm)
    if hashes['points']!=meta['points_sha256'] or meta.get('elevator_deg',0.)!=e or not meta['standard_ok']:
        raise RuntimeError('Checked trim grid changed before reuse')
    cache=base/'private-trim'
    cache.mkdir()
    pm.rename(cache/'polyMesh')
    fields={k:v for k,v in meta.items() if k not in ('disk_audit','neutral_hash')}
    (cache/'manifest.json').write_text(json.dumps(dict(hashes=hashes,elevator=e,thrust=T,
        neutral=meta['neutral_hash'],meta=fields),allow_nan=False))

def restore_trim(job,base,neutral,e,T,template):
    """Only for a single candidate and exact centre elevator and thrust."""
    cache=base/'private-trim'
    manifest=cache/'manifest.json'
    if not manifest.is_file():return None
    ref=json.loads(manifest.read_text())
    if ref['elevator']!=e or ref['thrust']!=T:return None
    if ref['neutral']!=neutral['points_sha256'] or ref['meta']['cells']!=neutral['cells']:
        raise RuntimeError('Cached trim does not belong to this neutral mesh')
    start=time.monotonic()
    job.mkdir()
    for name in ('model.json','mass.json','surface.json'):
        shutil.copyfile(base/name,job/name)
    case=job/'case'
    shutil.copytree(template,case)
    pm=case/'constant/polyMesh'
    shutil.copytree(cache/'polyMesh',pm,ignore=shutil.ignore_patterns('sets'))
    if inventory(pm)!=ref['hashes']:raise RuntimeError('Corrupt fixed-elevator mesh copy')
    meta=ref['meta']
    meta.update(reused_center_mesh=True,original_mesh_seconds=meta.get('mesh_seconds'),
                mesh_seconds=round(time.monotonic()-start,3))
    (job/'mesh.json').write_text(json.dumps(meta,allow_nan=False))
    return meta

def overlap(intervals):
    """Return solver-covered seconds, total worker seconds and peak concurrency."""
    events=[]
    for a,b in intervals:
        if b>a:events.extend(((a,1),(b,-1)))
    active=peak=0;covered=total=last=0.
    for at,inc in sorted(events):
        if active:
            covered+=at-last
            total+=active*(at-last)
        active+=inc;peak=max(peak,active);last=at
    return covered,total,peak

def valid(x):
    try:y=float(x)
    except (ValueError,TypeError):return None
    return y if math.isfinite(y) and y>=0 else None

class Timing:
    """Timers use monotonic clocks. The GPU counters are independent hardware samples."""
    def __init__(self):
        self.lock=threading.Lock()
        self.reset()

    def reset(self):
        self.start=time.monotonic()
        self.durations=Counter();self.calls=Counter();self.intervals=[]
        self.active=Counter();self.counts=Counter()
        self.samples=[];self.done=threading.Event();self.sampler=None

    def tick(self,name):
        with self.lock:self.counts[name]+=1

    @contextmanager
    def measure(self,name):
        a=time.monotonic()
        with self.lock:self.active[name]+=1
        try:yield
        finally:
            with self.lock:
                self.durations[name]+=time.monotonic()-a
                self.calls[name]+=1;self.active[name]-=1

    def solved(self,started,elapsed):
        # The runtime reports wall seconds from solver launch through diagnostics.
        # Exclude memory admission waits and input preparation before launch.
        now=time.monotonic()
        s=valid(elapsed)
        with self.lock:
            self.intervals.append((max(started,now-s) if s is not None else started,now))

    def sample(self):
        while not self.done.is_set():
            try:
                v=gpu517.metrics()
                row=(valid(v[2]),valid(v[1]),valid(gpu517._ram_mib()))
                with self.lock:self.samples.append(row)
            except Exception:
                # These samples are diagnostics only. Runtime admission still
                # calls its own mandatory memory probe before each launch.
                self.tick('missed_samples')
            self.done.wait(10)

    def begin(self,enabled):
        self.reset()
        if enabled:
            self.sampler=threading.Thread(target=self.sample,daemon=True,name='osprey-metrics')
            self.sampler.start()

    def end(self):
        self.done.set()
        if self.sampler:self.sampler.join()
        return self.summary()

    def live(self):
        with self.lock:
            util=self.samples[-1][0] if self.samples else None
            pct='n/a' if util is None else f'{util:.0f}%'
            return (f"{len(self.intervals)} solves · "
                    f"{self.active['runtime']} in runtime · {self.active['neutral']} meshing · "
                    f"{self.active['prepare']} preparing · {self.active['images']} rendering")

    def summary(self):
        with self.lock:
            wall=max(.001,time.monotonic()-self.start)
            covered,total,peak=overlap(self.intervals)
            samples=[x for x,_,_ in self.samples if x is not None]
            used=[x for _,x,_ in self.samples if x is not None]
            ram=[x for _,_,x in self.samples if x is not None]
            return dict(wall_s=round(wall,3),solver_covered_s=round(covered,3),worker_solver_s=round(total,3),
                solver_coverage_pct=round(100*covered/wall,2),peak_concurrent_solves=peak,
                mean_concurrent_solves=round(total/wall,3),successful_solver_calls=len(self.intervals),
                stages={n:dict(calls=self.calls[n],worker_s=round(t,3)) for n,t in self.durations.items()},
                counts=dict(self.counts),gpu_samples=len(samples),
                gpu_util_mean_pct=round(sum(samples)/len(samples),1) if samples else None,
                gpu_used_peak_mib=max(used,default=None),host_available_min_mib=min(ram,default=None),
                scope='Current session for this generation through coverage checks. Stage worker times overlap. '
                      'Solver coverage counts successful solver intervals including diagnostics, not device utilization. '
                      'Hardware counters sampled every 10 s when available. Cached conditions do not count as new solves.')
