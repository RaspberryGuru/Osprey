"""Extract measured, non-static UIUC curves for Osprey. Standard library only."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import urllib.request
import zipfile

URL = 'https://m-selig.ae.illinois.edu/props/download/UIUC-propDB.zip'
SHA256 = '089b66db10391b9a3ad53aac1b95fa63d24bb7130f0dc1e6a4e7d971c5645995'
# True diameter in inches, transcribed from the corresponding geometry plots.
# Two DA series use the same blade station file for both blade counts.
# No station data is provided for the volume 4 props.
SERIES = (
    (1, 'apce', 'APC Thin Electric', [('9x4.5', 9), ('9x6', 9), ('10x5', 10),
        ('10x7', 10), ('11x5.5', 11), ('11x7', 11), ('11x8', 11), ('11x8.5', 11), ('11x10', 11)]),
    (1, 'apcsf', 'APC Slow Flyer', [('11x7', 11)]),
    (1, 'apcsp', 'APC Sport', [('10x8', 10), ('11x7', 11), ('11x8', 11), ('11x9', 11)]),
    (1, 'grcp', 'Graupner CAM Prop', [('11x8', 11.20)]),
    (1, 'grcsp', 'Graupner CAM Slim', [('10x8', 9.90)]),
    (1, 'kyosho', 'Kyosho', [('10x7', 10), ('11x7', 11), ('11x9', 11)]),
    (1, 'ma', 'Master Airscrew G/F', [('11x8', 11)]),
    (1, 'mae', 'Master Airscrew Electric', [('10x7', 10.10), ('11x7', 11.10)]),
    (1, 'mas', 'Master Airscrew Scimitar', [('11x8', 11.10)]),
    (2, 'da4022', 'DA4022', [('9x6.75', 9.10)]),
    (2, 'da4052', 'DA4052', [('9x6.75', 9.05)]),
    (4, 'apce', 'APC Thin Electric', [('12x6', None), ('12x8', None), ('12x10', None)]),
)


def rows(z, file, header):
    lines = z.read(file).decode('ascii').splitlines()
    if lines[0].startswith('RPM average =') and file.endswith('_' + lines[0].split()[-1] + '.txt'):
        lines = lines[1:]
    if lines[0].split() != header.split():
        raise ValueError(f'Unexpected columns in {file}')
    table = [list(map(float, line.split())) for line in lines[1:] if line.strip()]
    width = len(header.split())
    if len(table) < 2 or any(len(r) != width or not all(map(math.isfinite, r)) for r in table):
        raise ValueError(f'Malformed data in {file}')
    if header.startswith('J '):
        # Volume 4 sometimes repeats the exact last observation or reverses J.
        table = sorted(set(map(tuple, table)))
    if any(b[0] <= a[0] for a, b in zip(table, table[1:])):
        raise ValueError(f'Non-increasing abscissae in {file}')
    return [r[:3] for r in table]


def extract(z):
    members = sorted(z.namelist())
    for vol, prefix, family, sizes in SERIES:
        root = f'UIUC-propDB/volume-{vol}/data/'
        for size, true_diam in sizes:
            diameter, pitch = map(float, size.split('x'))
            base = prefix + '_' + size
            geomfile = root + base + '_geom.txt' if vol != 4 else None
            geom = rows(z, geomfile, 'r/R c/R beta') if geomfile else []
            for blades in ([2, 3] if vol == 2 else [2]):
                key = base + ('_3b' if blades == 3 else '')
                pattern = re.compile(re.escape(root + key) + r'_[a-zA-Z0-9]+_(\d+)\.txt')
                curves = []
                for file in members:
                    match = pattern.fullmatch(file)
                    if match:
                        points = rows(z, file, 'J CT CP eta')
                        curves.append(dict(rpm=int(match[1]), points=points, file=file))
                if len(curves) < 2:
                    raise ValueError(f'Insufficient sweeps for {key}')
                name = family + ' ' + size.replace('x', '×') + (f' · {blades}B' if vol == 2 else '')
                prop = dict(id=key, name=name, diameter=diameter, pitch=pitch, blades=blades,
                            source=f'UIUC Vol. {vol}', geometry=geom, geometryFile=geomfile,
                            curves=sorted(curves, key=lambda c:c['rpm']))
                if true_diam is not None:
                    prop['diameterIn'] = true_diam
                yield prop


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, nargs='?',
                        help='Local UIUC-propDB.zip (otherwise downloaded)')
    args = parser.parse_args()
    if args.archive:
        raw = args.archive.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=90) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('UIUC archive changed. Review sources and diameter labels before rebuilding.')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        data = list(extract(archive))
    out = Path(__file__).with_name('catalogue.json')
    content = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    out.write_bytes((content + '\n').encode('utf-8'))
    curves = [q for prop in data for q in prop['curves']]
    count = sum(len(c['points']) for c in curves)
    print(f'{len(data)} propellers, {len(curves)} sweeps, {count} measurements')


if __name__ == '__main__':
    main()
