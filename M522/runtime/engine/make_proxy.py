"""Relative P2S wing-build burden. SI exceptions: coordinates in mm.

python make_proxy.py                  Recompute metrics from compact CAD inputs
python make_proxy.py --extract        Also extract inputs from the workspace CAD

The proxy measures gaps in a top projection. It does not model layer bridging,
load transfer, ribs, root saddle contact, supports, print orientation or strength.
"""
import json
import math
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EDGE = 112.0  # first common CAD station beyond the 100 mm central half-band
BED = 256.0  # nominal P2S axis envelope, no brim, seam or clearance allowance


def profile(model):
    """Extract chord extrema per symmetric CAD station and actual spar axes."""
    if model.get('sparFit', {}).get('ok') is False:
        raise ValueError('Resolve the spar fit before scoring')
    parts = model['parts']
    hull, = [p for p in parts if p['group'] == 'hull']
    hull_y = max(abs(v[1]) for ring in hull['sections'] for v in ring)
    rods = []
    for p in parts:
        if p['group'] == 'spar':
            x, y0, z = p['a']
            if p['b'] != [x, -y0, z] or y0 >= 0:
                raise ValueError('Screen requires symmetric unswept spars')
            rods.append([x, z, p['r'], -y0])
    wings = []
    for p in parts:
        if p['group'] != 'wing':
            continue
        stations = []
        for ring in p['sections']:
            x, y, _ = zip(*ring)
            if len(set(y)) != 1:
                raise ValueError('Expected planar stations')
            stations.append([abs(y[0]), min(x), max(x)])
        wings.append(stations)
    if len(wings) != 2 or wings[0] != wings[1]:
        raise ValueError('Asymmetric geometry requires separate screens')
    return dict(id=model['id'], hull_y=hull_y, rods=sorted(rods), stations=wings[0])


def measure(profile):
    """Evaluate station gaps, the tip extension and span-up print lower bounds."""
    (x1, z1, r1, end), (x2, z2, r2, end2) = profile['rods']
    if end != end2 or profile['hull_y'] >= EDGE or min(r1, r2) <= 0:
        raise ValueError('Unsupported spar or hull arrangement')
    s = profile['stations']
    tip = max(y for y, _, _ in s)
    if not EDGE < end <= tip or not any(y == EDGE for y, _, _ in s):
        raise ValueError('No common screening station or invalid spar extent')
    panel = [(y, x1-r1-le, te-x2-r2, te-le)
             for y, le, te in s if EDGE <= y <= end]
    gaps = {
        'leading_edge_mm': max(p[1] for p in panel),
        'trailing_edge_mm': max(p[2] for p in panel),
        'inter_spar_mm': x2 - r2 - x1 - r1,
        'tip_extension_mm': tip - end,
    }
    if min(gaps.values()) < 0 or min(min(p[1:3]) for p in panel) < 0:
        raise ValueError('Non-physical projected layout')
    width = max(p[3] for p in panel)
    return dict(id=profile['id'], **gaps,
                max_reach_mm=max(gaps.values()), limiting_gap=max(gaps,key=gaps.get),
                tube_surface_gap_mm=math.hypot(x1-x2, z1-z2)-r1-r2,
                segments_per_side=math.ceil((tip-EDGE)/BED),
                widest_screened_chord_mm=width,
                min_chord_pieces_at_widest=math.ceil(width/(BED*math.sqrt(2))))


def extract():
    load = lambda p: json.loads(Path(p).read_text())
    g025 = profile(load('/tmp/m5183/reference/model.json'))
    profiles = {'G025':g025, 'A08-B':profile(load(ROOT/'M5151/work/A08-B/model.json'))}
    with ZipFile(ROOT/'Osprey-M517-G031-data.zip') as z:
        for name in ['engine.js','spars.js','mass.js','render517.js']:
            if z.read('geometry/'+name) != (ROOT/'M517'/name).read_bytes():
                raise ValueError('Geometry engine mismatch')
        for name in [g025['id'], 'g031x2949', 'g023x0483', 'g025x2924']:
            src = z.read('parameters/'+name+'.json')
            data = json.loads(subprocess.check_output(['node',ROOT/'M517/render517.js'],input=src))
            r = profile(data['model'])
            if name == g025['id']:
                if r != g025:
                    raise ValueError('G025 CAD differs from archived campaign')
            else:
                profiles[name] = r
    return profiles


if __name__ == '__main__':
    src = HERE/'make_profiles.json'
    if '--extract' in sys.argv:
        src.write_text(json.dumps(extract(), allow_nan=False)+'\n')
    out = {k:measure(p) for k,p in json.loads(src.read_text()).items()}
    (HERE/'make_proxy.json').write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
    for label, m in out.items():
        print(label, f"{m['max_reach_mm']:.2f} mm", m['limiting_gap'],
              m['segments_per_side'], 'vertical sections per side minimum')
