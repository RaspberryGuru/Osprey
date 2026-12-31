"""Local CFD scratch, journaled writes on a persistent volume."""
import os, json, time, shutil, threading, tempfile, math, re, sys, traceback
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from contextlib import contextmanager
from pathlib import Path
import mesh517 as mesh, pop517 as pop, solver517 as solver, score517 as score, pictures517, review517
import powered, native520 as forcing, make_proxy, wind, passage87, podwall87
from store517 import Writer,bind,put,read,history,atomic,key,sha,canonical
REJECTIONS=(pop.InvalidGeometry,mesh.MeshReject,solver.SolveReject,score.Unbounded)
def printnow(*a):print(*a,flush=True)
def utc():return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
def small(v):return {k:v[k] for k in ('id','key','family','parents','heuristic','p','operator','blocks','strategy','novelty','slot','rarity','priority','inheritance','representations') if k in v}
def strip(v):
    return {k:v[k] for k in ('id','score','eligible','weight','lift','drag','pitch','command','support','reserve','efficiency','family','power','key','alpha','T','manufacture','stability','deficit')}
def childname(c):
    if not re.fullmatch('[A-Za-z0-9_-]{1,64}',c['id']):raise ValueError('Invalid candidate ID')
    return 'c-'+c['id']
def save_json(p,v):atomic(p,json.dumps(json.loads(canonical(v)),indent=2,ensure_ascii=False)+'\n')
def short(e):return type(e).__name__+' · '+str(e)[-500:]
import search519 as search
import pipeline520 as pipeline
def available_cpu():
    n=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else os.cpu_count() or 2
    try:
        a,b=Path('/sys/fs/cgroup/cpu.max').read_text().split()
        if a!='max':n=min(n,math.ceil(int(a)/int(b)))
    except OSError:pass
    return n

class PauseRequested(Exception):
    """Clean pause at a journal boundary."""

class Campaign:
    def __init__(self,root,work,config,revision,rt):
        self.root,self.work,self.cfg,self.rt=(Path(root),Path(work),config,rt)
        self.work.mkdir(exist_ok=True,parents=True)
        self.meta=dict(version='M5.20',code=revision,config={k:v for k,v in config.items() if k not in ('stop_on_plateau','one_generation')})
        self.sig=key(self.meta)
        self.hw=json.loads(canonical(rt.info))
        self.hwkey=key({k:self.hw[k] for k in self.hw if k not in ('free_mib','free_bytes','memory','time','cache','work','path')})[:16]
        self.steps=config['steps']
        if self.steps<160 or self.steps%16:raise ValueError('Use a multiple of 16 at or above 160 steps')
        self.count=config['count']
        if self.count!=32:raise ValueError('This configuration requires 32 CFD slots')
        self.lock=threading.Lock()
        self.statuslock=threading.Lock()
        self.active={};self.stop=threading.Event()
        n=available_cpu()
        self.mesh_slots=max(1,min(4,n-1 if n>2 else 1))
        self.cpu=threading.BoundedSemaphore(self.mesh_slots)
        self.solver_slot=threading.BoundedSemaphore(max(1,rt.workers))
        self.poolsize=min(8,self.count,self.mesh_slots+max(1,min(rt.workers,4)))
        self.latest='';self.epoch=time.monotonic()
        self.monitor=getattr(rt,'monitor',None)
        if self.monitor:
            self.poolsize=self.monitor.limit
            self.mesh_slots=self.monitor.limit
        self.timing=pipeline.Timing()
        self.extra_limit=min(3,max(0,rt.workers-1),self.mesh_slots)
        self.extra=threading.BoundedSemaphore(self.extra_limit)
    def stage(self,who,msg):
        with self.lock:
            if msg is None:self.active.pop(who,None)
            else:self.active[who]=msg
    def boundary(self):
        if self.monitor and self.monitor.pause_event.is_set():
            raise PauseRequested('Pause requested')
    def status(self,text,display=True):
        self.guard.check()
        line=f'{text}  ·  {(time.monotonic()-self.epoch)/60:.1f} min this session'
        with self.statuslock:atomic(self.root/'progress.txt',utc()+'   '+line+'\n'+self.latest+'\n')
        if self.monitor:self.monitor.log(line)
        if display:printnow(line)
    @contextmanager
    def slot(self,mutex):
        with self.timing.measure('cpu_wait' if mutex is self.cpu else 'solver_wait'):
            if self.monitor:self.monitor.acquire()
            else:mutex.acquire()
        try:
            self.guard.check()
            if self.stop.is_set():raise InterruptedError('Campaign paused')
            yield
        finally:
            if self.monitor:self.monitor.release()
            else:mutex.release()
    def fresh(self,c,dest):
        here=self.local/childname(c)
        if not (here/'ready.json').exists():
            self.stage(c['id'],'building airframe')
            with self.slot(self.cpu),self.timing.measure('neutral'):
                with self.timing.measure('geometry'):pop.build(c,here)
                self.stage(c['id'],'surface checks')
                def surface_ready(info):
                    self.stage(c['id'],'volume mesh')
                    if c['id']=='G025':
                        self.status(f"G025 surface PASS · {info['faces']:,} triangles · building volume mesh")
                try:
                    with self.timing.measure('mesh'):
                        mesh.prepare(here,self.rt.foam_env,'cruise',on_skin=surface_ready)
                except (mesh.MeshReject,RuntimeError):
                    for name in ('surface.json','surface.log','surfaceConvert.log','predicates.log'):
                        if (here/name).is_file():atomic(dest/name,(here/name).read_bytes())
                    raise
                self.stage(c['id'],'disk refinement')
                with self.timing.measure('disk_mesh'):meta=powered.finish(here,self.rt.foam_env,c['p'])
                model=powered.load(here/'model.json')
                with self.timing.measure('geometry_checks'):
                    meta['wall_features']=podwall87.check(here,model)
                    meta['passage']=passage87.verify(here,model)
            with self.timing.measure('drive_write'):
                save_json(dest/'pod-check.json',dict(wall=meta['wall_features'],duct=meta['passage'],
                          skin=meta['skin_sha256'],points=meta['points_sha256']))
                for name in ('mass.json','screen.json','surface.json'):
                    atomic(dest/name,(here/name).read_bytes())
            save_json(here/'ready.json',meta)
        return here,powered.load(here/'ready.json')
    def condition(self,c,folder,tag,op,hist=None,prepared=None):
        cid=c['id']
        fp=key([self.sig,cid,c['p'],tag,op])
        saved=folder/(tag+'.json.gz')
        if saved.exists():
            x=read(saved)
            if x['fingerprint']!=fp:raise RuntimeError('Mismatched solve checkpoint '+str(saved))
            if any(not (folder/n).exists() or sha((folder/n).read_bytes())!=h for n,h in x['images'].items()):
                raise IOError('Field image checksum failed '+str(folder))
            self.timing.tick('reused_condition')
            return x
        self.boundary()
        base,neutral=self.fresh(c,folder) if prepared is None else prepared
        self.boundary()
        task=cid if hist is not None else cid+'/'+tag
        a,e,T=op
        if cid=='G025':self.status(f'G025 · {tag} · α {a:+.3f}° · δ {e:+.3f}° · {T:.3f} N per disk')
        self.stage(task,'preparing '+tag)
        with tempfile.TemporaryDirectory(dir=self.local) as d:
            job=Path(d)/tag
            with self.slot(self.cpu),self.timing.measure('prepare'):
                meta=None
                if tag in ('a_low','a_high'):
                    meta=pipeline.restore_trim(job,base,neutral,e,T,mesh.home/'base')
                if meta is None:
                    with self.timing.measure('trim_mesh'):
                        meta=mesh.prepare(job,self.rt.foam_env,'trim',baseline=base,degrees=e)
                else:self.timing.tick('reused_trim_mesh')
                if meta['cells']!=neutral['cells']:raise RuntimeError('Unexpected topology change')
                save_json(job/'op.json',dict(alpha=a,delta=e,T=T))
                power=powered.install(job,base,c['p'],T,install_source=self.rt.install_source) if hasattr(self.rt,'install_source') else powered.install(job,base,c['p'],T)
                meta.update(disk_audit=power['disk'],neutral_hash=neutral['points_sha256'])
            self.stage(task,tag+' · solver queue')
            def tick(n):self.stage(task,f'{tag} {int(n)}/{self.steps}')
            with self.slot(self.solver_slot),self.timing.measure('runtime'):
                self.boundary()
                started=time.monotonic()
                output=self.rt.solve(job,'trim',self.steps,tick)
                self.timing.solved(started,output.get('solver_seconds'))
                if self.monitor:self.monitor.timed(time.monotonic()-started)
            power['measured']=getattr(self.rt,'check_log',forcing.check_log)((job/'solve.log').read_text(),power['source'],power['expected'])
            mass=powered.load(base/'mass.json')
            stats=score.balance(score.summarize(output['trace'],self.steps),op,mass,powered.hub(c['p'])[2])
            final=False; nxt=None
            if hist is not None:
                nxt=score.advance(hist+[stats])
                final=stats['balanced'] or len(hist)>=3 or max(abs(t-u) for t,u in zip(nxt,op))<1e-5
            images={};render={};flow=None
            if hist is not None and c['p']['duct'] in ('nose','twin','scoop'):
                with self.slot(self.cpu),self.timing.measure('flux'):
                    flow=passage87.measure(base,job,powered.load(base/'model.json'),self.steps)
                if flow is None:raise RuntimeError('Missing duct field')
                if final:
                    save_json(folder/'passage.json',flow)
                    if flow['flow_status'] in ('flow imbalance','unresolved'):
                        self.guard.check()
                        put(folder/'unreliable-flow.json.gz',dict(op=op,flow=flow,solver=output,hardware=self.hwkey))
                        raise mesh.MeshReject('Unresolved passage flux · '+flow['flow_status'])
            if final:
                self.stage(cid,'pressure + wake')
                with self.slot(self.cpu),self.timing.measure('images'):
                    render=pictures517.render(job/'case',self.steps,15,job/'images',cid,c['p'])
                    from particle_capture import capture
                    self.stage(cid,'3D particles')
                    try:tracks=capture(job,cid,self.steps,meta)
                    except Exception as exc:
                        render['particle_error']=str(exc)[-350:]
                        self.status(f'Particle view unavailable · {cid} · {exc}')
                    else:images['paths.json']=sha(tracks)
                with self.timing.measure('drive_write'):
                    if 'paths.json' in images:atomic(folder/'paths.json',tracks)
                    for n in ('pressure.webp','wake.webp'):
                        b=(job/'images'/n).read_bytes();atomic(folder/n,b);images[n]=sha(b)
                if stats['balanced'] or cid=='G025':
                    with self.timing.measure('freeze_trim'):
                        pipeline.save_trim(job,base,meta,e,T)
            x=dict(fingerprint=fp,hardware=self.hwkey,condition=tag,op=op,
                   mesh=meta,loads=stats,passage=flow,images=images,render=render,solver=output,utc=utc(),final=final,next=nxt,power=power)
            self.guard.check()
            with self.timing.measure('drive_write'):put(saved,x)
            return x
    def perturbations(self,c,folder,panel):
        # Only fixed-centre perturbations are independent. Freeze the candidate
        # baseline before sharing it, including after a partial session restart.
        self.boundary()
        cid=c['id']
        prepared=None
        if any(not (folder/(tag+'.json.gz')).exists() for tag,_ in panel):
            prepared=self.fresh(c,folder)
        self.stage(cid,None)
        def trial(item):
            tag,op=item
            try:return self.condition(c,folder,tag,op,prepared=prepared)
            finally:self.stage(cid+'/'+tag,None)
        # Use spare workers when parallel admission is safe. CPU and CUDA
        # semaphores and the solver's per-grid VRAM/RAM guards still apply.
        extra=0
        try:
            if (cid!='G025' or self.monitor) and self.extra_limit and prepared is not None:
                ram=pipeline.gpu517._ram_mib()
                if ram and ram>6144 and shutil.disk_usage(self.local).free>4*1024**3:
                    limit=min(len(panel)-1,self.extra_limit,max(0,int((ram-4096)//2304)))
                    while extra<limit and self.extra.acquire(blocking=False):extra+=1
            if not extra:return {t:trial((t,op)) for t,op in panel}
            self.timing.tick('parallel_panel')
            # The parent worker runs one independent probe, then takes more
            # when no helper was available. Never start a second writer for a tag.
            results={};errors={}
            with ThreadPoolExecutor(max_workers=extra,thread_name_prefix='perturb') as workers:
                jobs={t:workers.submit(trial,(t,op)) for t,op in panel[1:1+extra]}
                for t,op in [panel[0]]+panel[1+extra:]:
                    try:results[t]=trial((t,op))
                    except Exception as exc:
                        errors[t]=exc;break
                for t,f in jobs.items():
                    try:results[t]=f.result()
                    except Exception as exc:errors[t]=exc
            if errors:
                # Do not let a candidate rejection hide a runtime failure.
                for t,_ in panel:
                    if t in errors and not isinstance(errors[t],REJECTIONS):raise errors[t]
                for t,_ in panel:
                    if t in errors:raise errors[t]
            return {t:results[t] for t,_ in panel}
        finally:
            for _ in range(extra):self.extra.release()
    def evaluate(self,c,folder,ref=None):
        path=folder/'result.json'
        fp=key([self.sig,small(c),ref])
        if path.exists():
            old=read(path)
            if old['fingerprint']!=fp:raise RuntimeError('Stored candidate does not match plan')
            self.timing.tick('reused_candidate')
            return old['row']
        self.boundary()
        try:
            save_json(folder/'parameters.json',small(c))
            op=score.START
            h=[];trials={};grids=set();computers=set()
            for i in range(4):
                x=self.condition(c,folder,'center'+str(i),op,h)
                h.append(x['loads'])
                grids.add(x['mesh']['neutral_hash']);computers.add(x['hardware'])
                if x['final']:break
                op=x['next']
            if not x['final']:raise RuntimeError('Unfinished center')
            put(folder/'cruise.json.gz',x)
            trials['cruise']=x
            a,e,T=op
            # Keep the elevator pair symmetric inside the validated mesh motion range.
            step=min(2.,6.-abs(e))
            if x['loads']['balanced'] or c['id']=='G025':
                panel=[('a_low',[a-.75,e,T]),('a_high',[a+.75,e,T])]
                if step>=.5:panel+=[('e_low',[a,e-step,T]),('e_high',[a,e+step,T])]
                trials.update(self.perturbations(c,folder,panel))
            if len(grids|{v['mesh']['neutral_hash'] for v in trials.values()})!=1:
                raise RuntimeError('Neutral grid changed across paired samples')
            mass=powered.load(folder/'mass.json')
            try:
                # On a restart a finished solve may have no local scratch.
                here=self.local/childname(c)
                if not (here/'model.json').exists():pop.build(c,here)
                layout=make_proxy.measure(make_proxy.profile(powered.load(here/'model.json')))
            except ValueError:layout=None
            row=score.rank(small(c),{k:v['loads'] for k,v in trials.items()},mass,layout,
                x['power']['motor']['total'],all(q['mesh']['extended_ok'] for q in trials.values()))
            row.update(passage=x['passage'],coverage=pop.coverage(c),mass_g=mass.get('g'),cg_mm=mass.get('cg'))
            if x['passage'] and x['passage']['mass_g_s']<0:row['flags'].append('reverse duct flow')
            row.update(cells=x['mesh']['cells'],attempts=len(h),hardware=sorted(computers|{v['hardware'] for v in trials.values()}),
                       initial=h[0]['residual'],particle_capture='paths.json' in x['images'])
            if len(row['hardware'])>1:row['flags'].append('multiple solver configurations')
            if not row['particle_capture']:row['flags'].append('particle data unavailable')
        except REJECTIONS as exc:
            row=dict(**small(c),valid=False,reason=short(exc))
        finally:
            self.stage(c['id'],None)
            # Only disposable, per-candidate scratch. Every helper has joined.
            here=self.local/childname(c)
            if here.exists():shutil.rmtree(here)
        self.guard.check()
        put(path,dict(fingerprint=fp,row=row))
        return row
    def control(self):
        folder=self.root/'reference'/self.hwkey
        with tempfile.TemporaryDirectory(dir=self.work,prefix='anchor-') as d:
            self.local=Path(d)
            row=self.evaluate(pop.baseline(),folder)
            if not row['valid']:raise RuntimeError('G025 failed. '+row['reason'])
            if not row['particle_capture']:raise RuntimeError('G025 particle capture failed. Check VTK installation and the saved render diagnostic before starting a new campaign.')
            if any(abs(x)>t for x,t in zip(row['initial'],[1.2,.55,.14])):
                raise RuntimeError('G025 differs from the powered OpenFOAM reference. Examine reference/ before evolving.')
            if row['slope_Nm_deg'] is None or row['slope_Nm_deg']+row['slope_guard']>=0:
                raise RuntimeError('Unresolved or reversed G025 elevator response')
            f=self.root/'anchor.json'
            if not f.exists():put(f,row)
            anchor=read(f)
            if any(abs(x-y)>t for x,y,t in zip(row['initial'],anchor['initial'],[.65,.28,.10])):
                raise RuntimeError('G025 mismatch across solver configurations')
            self.status(f"Calibration only · G025 · {row['status']} · α {row['alpha']:+.2f}° δ {row['command']:+.2f}° · {row['power']:.1f} W · particles verified")
            return anchor
    def winds(self,c,folder):
        info=dict(status='route sensitivity only' if c['eligible'] else 'off trim · route withheld',
            routes=[wind.energy(c['power'],r) for r in wind.route_grid()] if c['eligible'] else [],
            gust_grade=None,wind_grade=None)
        put(folder/'wind.json',info)
        return info
    def ensure_pods(self,queue,valid,bad,out,ref):
        # Fill missing obligations from the same frozen reserve order. Never
        # replace a failed air passage silently with another closed body.
        required={'camera','nose','fins'}
        def missing():return required.difference(*(pop.coverage(r) for r in valid))
        for c in queue:
            needed=missing()
            if not needed:break
            if not needed.intersection(pop.coverage(c)):continue
            self.status('Checking reserved pod case · '+c['id']+' · missing '+', '.join(sorted(needed)))
            r=self.evaluate(c,out/childname(c),ref)
            (valid if r['valid'] else bad).append(r)
        if missing():
            save_json(out/'coverage-hold.json',dict(missing=sorted(missing()),completed=valid,excluded=bad))
            raise RuntimeError('Required pod checks unresolved · '+', '.join(sorted(missing()))+'. See coverage-hold.json')
        requested=required|{'quad','mixed','short','mid','long','airfoil','dome-pod','ellipse','semi','joint'}
        # Keep the hard flight panel and seek missing geometry bands in the
        # same frozen order. No reruns of failed or already accepted cases.
        done={v['id'] for v in valid+bad}
        trials=0
        for c in queue:
            gaps=requested.difference(*(pop.coverage(r) for r in valid))
            if not gaps or trials>=5:break
            if c['id'] in done or not gaps.intersection(pop.coverage(c)):continue
            self.status('Diversity replacement · '+c['id']+' · '+', '.join(sorted(gaps)))
            r=self.evaluate(c,out/childname(c),ref)
            (valid if r['valid'] else bad).append(r)
            trials+=1
        search.top_up_joint(queue,valid,bad,lambda c:self.evaluate(c,out/childname(c),ref),self.status)
        proof={k:sorted(r['id'] for r in valid if k in pop.coverage(r)) for k in sorted(requested)}
        absent=[k for k,ids in proof.items() if not ids]
        if absent:self.status('Diversity gaps after reserves · '+', '.join(absent))
        return proof
    def batch(self,gen,plan,out,ref):
        queue=plan['selected']+plan['reserve']
        valid=[];bad=[];futures={};idx=0
        # Consume a fixed prefix in order. Restarts cannot change the parent pool
        # because one worker happened to finish before another.
        with ThreadPoolExecutor(max_workers=self.poolsize) as pool:
            try:
                while futures or (idx<len(queue) and len(valid)<self.count):
                    while idx<len(queue) and len(futures)<(self.monitor.workers if self.monitor else self.poolsize) and len(valid)+len(futures)<self.count:
                        self.boundary()
                        c=queue[idx];idx+=1
                        futures[pool.submit(self.evaluate,c,out/childname(c),ref)]=c
                    done,_=wait(futures,timeout=2 if self.monitor else 20,return_when=FIRST_COMPLETED)
                    if self.monitor and not done:continue
                    for fut in done:
                        c=futures.pop(fut);r=fut.result()
                        (valid if r['valid'] else bad).append(r)
                        if r['valid']:
                            n=len(valid)
                            msg='█'*int(14*n/self.count)+'░'*(14-int(14*n/self.count))
                            flow=r.get('passage')
                            extra=f" · {flow['mass_g_s']:+.2f} g/s · spread {flow['imbalance_pct']:.2f}%" if flow else ''
                            self.status(f"G{gen:03} {msg} {n}/{self.count} saved · {c['id']} · {r['score']:.2f} · L/W {r['lift']/r['weight']:.3f} · δ {r['command']:+.2f}° · {r['status']}{extra}")
                        else:
                            self.status(f"G{gen:03} · {c['id']} excluded · {r['reason'][:165]} · {len(bad)} exclusions")
                    if not done:
                        with self.lock:active='  |  '.join((k+' '+v) for k,v in sorted(self.active.items()))
                        self.status(f'G{gen:03} · {len(valid)}/{self.count} saved · '+self.timing.live()+' · '+active)
            except PauseRequested:
                # Join running conditions so their fields and traces are durable.
                wait(futures)
                for future in futures:
                    try:future.result()
                    except PauseRequested:pass
                raise
            except BaseException:
                self.stop.set()
                for f in futures:f.cancel()
                self.rt.cancel()
                raise
        proof=self.ensure_pods(queue[idx:],valid,bad,out,ref)
        save_json(out/'coverage.json',proof)
        self.status('Coverage among usable screens · '+ ' · '.join(k+' '+str(len(v)) for k,v in proof.items()))
        if len(valid)<max(3,math.ceil(self.count*.5)):
            raise RuntimeError(f'Only {len(valid)} usable designs from {len(queue)} attempts. Check mesh/solver exclusions before ranking.')
        return sorted(valid,key=score.order),sorted(bad,key=lambda c:c['id'])
    def run(self):
        with Writer(self.root) as self.guard:
            bind(self.root/'campaign.json',self.meta)
            put(self.root/'hardware'/(self.hwkey+'.json'),self.hw)
            prior=history(self.root,self.sig)
            self.status(f'Restored {len(prior)} complete generations · {self.monitor.workers if self.monitor else self.rt.workers} workers · no time cutoff')
            start_n=len(prior)
            if prior:
                self.latest=prior[-1]['review']
                z=self.root/self.latest
                if not z.exists() or sha(z.read_bytes())!=prior[-1]['review_sha256']:
                    raise IOError('Latest review is missing or corrupt. Check the campaign volume before continuing.')
            try:
                if (self.root/'STOP_AFTER_GEN').exists():return self.pause('Remove STOP_AFTER_GEN to continue')
                if prior and self.should_stop(prior):return self.pause('Score plateau already reached')
                self.status('Solver check only · G025 is excluded from all generations and breeding')
                self.boundary()
                anchor=self.control()
                while True:
                    self.guard.check()
                    if (self.root/'STOP_AFTER_GEN').exists():return self.pause('Clean pause at generation boundary')
                    self.boundary()
                    i=len(prior)+1
                    if self.monitor:self.monitor.generation=i
                    out=self.root/f'gen-{i:03d}'
                    self.timing.begin(True)
                    prev=key(prior[-1]) if prior else self.sig
                    parents=prior[-1]['parents'] if prior else []
                    planfile=out/'plan.json'
                    if planfile.exists():
                        plan=read(planfile)
                        if plan['previous']!=prev:raise RuntimeError('Stale partial generation plan')
                    else:
                        self.status(f'G{i:03} · crossing component libraries and checking shortlisted CAD')
                        with self.timing.measure('plan'):
                            plan=pop.propose(i,parents,self.cfg['seed'],self.count,prior,preflight=self.rt.foam_env,progress=self.status)
                        plan['previous']=prev
                        put(planfile,plan)
                    ids=[c['id'] for c in plan['selected']+plan['reserve']]
                    if len(set(ids))!=len(ids):raise RuntimeError('Repeated candidate id')
                    s=plan['stats']
                    self.status(f"G{i:03} · {sum(bool(v.get('skin_check',{}).get('closed')) for v in plan['selected'])}/{self.count} surfaces checked · {len(s['library_sizes'])} component families")
                    self.status(f"G{i:03} · {s['proposals']:,} proposals · {s['unique']:,} unique · {len(s['families'])} sampling groups · target {self.count} new CFD designs")
                    with tempfile.TemporaryDirectory(dir=self.work,prefix=f'g{i:03}-') as scratch:
                        self.local=Path(scratch)
                        rows,rejects=self.batch(i,plan,out,anchor['drag'])
                        timing=self.timing.end()
                        timing.update(hardware=self.hwkey,generation=i,cpu_slots=self.mesh_slots,solver_limit=self.monitor.workers if self.monitor else self.rt.workers,
                                      attempted=len(rows)+len(rejects),ranked=len(rows))
                        save_json(out/'timing.json',timing)
                        self.status(f"G{i:03} · {timing['successful_solver_calls']} new solves · solver time coverage {timing['solver_coverage_pct']:.1f}% · {timing['counts'].get('reused_trim_mesh',0)} reused trim meshes")
                        # Route sensitivity stays separate from the selection score.
                        leader=rows[0]
                        ranked,selection=search.breeders(parents+rows,prior)
                        if any(v['id']=='G025' for v in ranked):raise RuntimeError('Solver control leaked into parent pool')
                        save_json(out/'selection.json',dict(seats=selection,description='Four ranked leaders, then merit, geometry distance and trait rarity within trim tiers. No flight score bonus.'))
                        best=ranked[0]
                        save_json(out/'preliminary.json',dict(rows=rows,excluded=rejects))
                        self.status(f"G{i:03} · {len(rows)} ranked · route sensitivity next · saved provisional table")
                        wind=self.winds(leader,out/childname(leader))
                        point=dict(generation=i,**strip(best),fresh=len(rows),minimum=math.ceil(self.count*.75),
                                   new_leader=leader['id'],new_score=leader['score'],exclusions=len(rejects))
                        timeline=[r['point'] for r in prior]+[point]
                        record=dict(generation=i,previous=prev,point=point,parents=ranked,wind=wind,timing=timing,
                                    selection=selection,trait_counts=search.distribution(rows),
                                    attempted_keys=sorted(a['key'] for a in rows+rejects),
                                    reference=anchor['id'],hardware=self.hwkey,pod_coverage=powered.load(out/'coverage.json'),ranking=[strip(r) for r in rows])
                        self.guard.check()
                        relative,digest=review517.write(self.root,out,record,rows,rejects,plan,anchor,timeline)
                        record.update(review=relative,review_sha256=digest,finished=utc())
                        self.guard.check()
                        put(out/'checkpoint.json',record)
                        prior.append(record)
                        self.latest=relative
                        save_json(self.root/'trend.json',timeline)
                        self.status(f"CHECKPOINT G{i:03} · new leader {leader['id']} {leader['score']:.2f} · best retained {best['id']} {best['score']:.2f} · {wind['status']}")
                        printnow('Review ·',self.root/relative)
                    if (self.root/'STOP_AFTER_GEN').exists():return self.pause('Clean pause after checkpoint')
                    if self.cfg.get("one_generation") and len(prior)>start_n:return self.pause("Single generation completed")
                    if self.should_stop(prior):
                        return self.pause('Ten-round score plateau · screening stopped, no validation launched')
            except PauseRequested:
                return self.pause('Paused at a condition boundary')
            except KeyboardInterrupt:
                self.stop.set();self.rt.cancel()
                return self.pause('Interrupted · resume from the dashboard')
            except BaseException as exc:
                self.stop.set();self.rt.cancel()
                self.status('HOLD · '+short(exc))
                atomic(self.root/'last_error.txt',utc()+'\n'+traceback.format_exc()[-5000:])
                raise
            finally:
                self.timing.end()
    def should_stop(self,prior):
        return self.cfg['stop_on_plateau'] and score.plateau([v['point'] for v in prior])
    def pause(self,why):
        self.status(why+' · checkpoints retained')
        if self.latest:printnow('Latest complete review ·',self.root/self.latest)
        return why
