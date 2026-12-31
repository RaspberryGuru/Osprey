"""Container entry point for the M5.22 Apple Silicon benchmark."""
from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
import json
import math
import os
import tempfile
import uuid

import airframe
import metrics
import native520
import pop517
import predict
import probes
from campaign517 import save_json
from store517 import Writer, bind, put, read, sha, key

HERE = Path(__file__).resolve().parent


def fingerprint(rt):
    sources = [p for p in HERE.glob('*') if p.is_file() and not p.name.startswith('test_') and p.suffix in ('.py','.json','.sh')]
    sources += [p for p in (HERE/'blood').glob('*') if p.is_file() and p.suffix in ('.blood','.c','.py','.sh')]
    sources.append(HERE/'test_flow.py')
    return dict(test='M5.22.6', hardware=rt.info, image=os.getenv('OSPREY_IMAGE_ID', 'local'),
                files={str(p.relative_to(HERE)):sha(p.read_bytes()) for p in sources})


def probe(rt, root, scratch, lease, mode):
    dest = root/'preflight'
    dest.mkdir(exist_ok=True)
    started = monotonic()
    check = probes.smoke(rt, scratch/'fixture', dest)
    if mode != 'smoke':
        # The fast fixture validates the restart policy. On actual-aircraft
        # runs the host gate receives two snapshots from G025 instead.
        for frame in check['frames']:
            (dest/'blood'/f"{frame['step']:04d}.bin").unlink()
        check['frames'] = []
        folder = scratch/'aircraft'
        folder.mkdir()
        check.update(probes.pilot(rt, folder, dest, lease))
    check.update(historical_validation=predict.leave_one_out(), seconds=monotonic()-started)
    lease.check()
    put(dest/'prepared.json', check)
    print('OpenFOAM preflight complete · waiting for native Blood check')


def verify(root, mode):
    work = root/'preflight'
    info = read(work/'prepared.json')
    b = json.loads((work/'blood/blood.json').read_text())
    expected = [(v['step'],v['cells'],v['directed_faces']) for v in info['frames']]
    actual = [(v['step'],v['cells'],v['directed_faces']) for v in b['frames']]
    if (b['status'] != 'PASS' or b['precision'] != 'FP64' or b['blood'] != '0.0.28'
            or len(b['fields'])!=7 or expected != actual or len(expected)!=2
            or any(not 0<=f['max_abs']<=1.e-5 or len(f['relative_l2'])!=7 or not all(math.isfinite(v) and 0<=v<=1.e-9
                   for v in f['relative_l2']) for f in b['frames'])):
        raise RuntimeError('Blood operator mismatch')
    if mode != 'smoke' and info.get('aircraft') != 'G025':
        raise RuntimeError('A duct-only folder cannot be used as an aircraft benchmark')
    evidence = dict(probe=info, blood=b)
    sens = work/'blood/sensitivity.json'
    if sens.is_file():
        evidence['storage_probe'] = json.loads(sens.read_text())
    # The host check is a prerequisite, never a timed solver replacement.
    bind(work/'gate.json', evidence)
    for step,_,_ in expected:
        (work/'blood'/f'{step:04d}.bin').unlink(missing_ok=True)
    return evidence


def measure(rt, root, lease, mode, evidence, fingerprint):
    designs = [pop517.baseline()] + json.loads((HERE/'panel.json').read_text())
    exclude = [c['id'] for c in designs]
    if mode == 'pair':
        designs = designs[:1]
    pairs = []
    for idx, design in enumerate(designs):
        cid = design['id']
        results = {}
        # Alternate order to reduce warm cache and thermal bias. All arms have
        # their own fresh neutral mesh. No reference fields train the trial.
        names = ['reference','trial'] if idx%2 == 0 else ['trial','reference']
        for name in names:
            path = root/cid/(name+'.json')
            signature = key([fingerprint, design, name, exclude])
            if path.is_file():
                saved = read(path)
                if saved['signature'] != signature:
                    raise RuntimeError('Benchmark revision or input changed')
                results[name] = saved['result']
                print(f'{cid} · {name} · restored complete evaluation')
                continue
            print(f'{idx+1}/{len(designs)} · {cid} · {name} · fresh geometry')
            dest = root/cid/(name+'-'+uuid.uuid4().hex[:10])
            with tempfile.TemporaryDirectory(prefix='m522-frame-') as storage:
                data = airframe.evaluation(rt, Path(storage), dest, design, name=='trial', exclude, lease)
            lease.check()
            put(path, dict(signature=signature, folder=dest.name, result=data))
            results[name] = data
            print(f"{cid} · {name} · {data['seconds']/60:.2f} min · {data['attempts']} trim solves"
                  f" · {data['row']['status']} · score {data['row']['score']:.3f}")
        pairs.append((results['reference'], results['trial']))
        data = metrics.report(pairs)
        if len(pairs) < len(designs):
            data.update(decision='IN PROGRESS', qualified_speedup=None, meets_2x=None)
        print(f"{cid} · {data['comparisons'][-1]['status']} · cumulative raw ratio {data['raw_time_ratio']:.3f}×")
        print('  reasons', data['comparisons'][-1]['reasons'])
        save_json(root/'report.json', dict(mode=mode, complete=len(pairs)==len(designs),
                  hardware=rt.info, controls=evidence, comparison=data))
    print('Serial evaluation comparison ·', data['decision'], '· qualified ratio', data['qualified_speedup'])


def main():
    p = ArgumentParser()
    p.add_argument('command', choices=['prepare','measure'])
    p.add_argument('mode', choices=['smoke','quick','pair','full'])
    p.add_argument('output', type=Path)
    args = p.parse_args()
    root = args.output.resolve()
    root.mkdir(exist_ok=True, parents=True)
    with Writer(root) as lease, tempfile.TemporaryDirectory(prefix='m522-') as tmp:
        scratch = Path(tmp)
        rt = native520.Runtime(scratch)
        ident = fingerprint(rt)
        bind(root/'manifest.json', ident)
        print('OpenFOAM v1912 · FP64 ·',rt.info['arch'],'· CPU only')
        if args.command == 'prepare':
            probe(rt, root, scratch, lease, args.mode)
            return
        evidence = verify(root, args.mode)
        save_json(root/'checks.json', evidence)
        print('FP64 gate passed · independent of trim and ranking')
        if args.mode in ('quick','smoke'):
            print('No full aircraft timing or design-ranking claim in this mode.')
            return
        measure(rt, root, lease, args.mode, evidence, ident)


if __name__ == '__main__':
    main()
