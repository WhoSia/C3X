"""Source-locked SF16 archive inspector, independent of chess engines and NumPy."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

SOURCE = '68e1e9b3811e16cad014b590d7443b9063b3eb52'
NETWORK = '5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b'
CATALOG = {
    'b': ('3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d', 'R82B_ACTIVATIONS.json', 'R82B_ENGINE_SHA.txt'),
    'c': ('bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8', 'R82C_ACTIVATIONS.json', 'R82C_ENGINE_SHA.txt'),
    'readout': ('0750a70cce0da50297292ebfeee698a86280d900cb0d2f68d3eac141cd76b01e', 'R83B_READOUT.json', 'R83_ENGINE_SHA.txt'),
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path, kind):
    expected, member, manifest = CATALOG[kind]
    raw = Path(path).read_bytes()
    require(digest(raw) == expected, 'ARCHIVE_SHA_' + kind)
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, 'ARCHIVE_CRC')
        require(NETWORK in [line.split()[0] for line in z.read(manifest).decode().splitlines() if line.strip()], 'NETWORK_ID')
        data = z.read(member)
    return json.loads(data), digest(data)

def vector(x, n, lo, hi):
    require(isinstance(x, list) and len(x) == n and all(type(v) is int and lo <= v <= hi for v in x), 'VECTOR_CONTRACT')
    return x

def trunc(n, d):
    return (1 if n >= 0 else -1) * (abs(n) // d)

def clip(x):
    return min(127, max(0, x >> 6))

def square(x):
    return min(127, (x*x) >> 19)

def inspect_activation(a, groups):
    i32 = (-2**31, 2**31-1)
    fc0 = vector(a['fc0'], 16, *i32)
    fc1 = vector(a['fc1'], 32, *i32)
    ac1 = vector(a['ac1'], 32, 0, 127)
    mixed = vector(a['mixed0'], 30, 0, 127)
    vector(a['transform'], 1536, 0, 127)
    meta = vector(a['meta'], 3, *i32)
    scalar = vector(a['scalar'], 3, *i32)
    bucket, psqt, turn = meta
    require(0 <= bucket < 8 and turn in (0, 1), 'BUCKET_TURN')
    require(mixed == [square(v) for v in fc0[:15]] + [clip(v) for v in fc0[:15]], 'MIXED0_PARITY')
    require(ac1 == [clip(v) for v in fc1], 'AC1_PARITY')
    g = groups[str(bucket)]
    w = vector(g['weights'], 32, -128, 127)
    bias = g['bias']
    require(type(bias) is int and i32[0] <= bias <= i32[1], 'BIAS')
    fc2 = bias + sum(wi*ai for wi, ai in zip(w, ac1))
    skip = trunc(fc0[15]*9600, 8128)
    require([fc2, skip, fc2+skip] == scalar, 'SCALAR_PARITY')
    return dict(bucket=bucket, turn=turn, psqt=psqt, ac1=ac1, w=w, bias=bias, fc2=fc2, skip=skip, positional=fc2+skip)

def contrast(a, b):
    require(a['turn'] == b['turn'], 'CONTRAST_POV')
    # Doubled symmetric decomposition: no floating-point rounding or anchor bias.
    activation2 = [(wa+wb)*(xa-xb) for wa,wb,xa,xb in zip(a['w'],b['w'],a['ac1'],b['ac1'])]
    head2 = [(wa-wb)*(xa+xb) for wa,wb,xa,xb in zip(a['w'],b['w'],a['ac1'],b['ac1'])]
    bias2 = 2*(a['bias']-b['bias'])
    skip2 = 2*(a['skip']-b['skip'])
    target2 = 2*(a['positional']-b['positional'])
    require(sum(activation2)+sum(head2)+bias2+skip2 == target2, 'CONTRAST_PARITY')
    return dict(buckets=[a['bucket'],b['bucket']], child_turn=a['turn'], activation2=activation2, head2=head2, bias2=bias2, skip2=skip2, positional_delta2=target2, psqt_delta=a['psqt']-b['psqt'])

def audit(data, groups):
    require(set(groups) == {str(i) for i in range(8)}, 'HEAD_COVERAGE')
    counts, buckets = Counter(), Counter()
    rows, seen = [], set()
    for r in data['records']:
        require(r['case'] not in seen and len(r['children']) == 2 and [c['uci'] for c in r['children']] == r['pair'] and len(set(r['pair'])) == 2, 'ROOT_IDENTITY')
        seen.add(r['case'])
        counts['roots'] += 1
        states = []
        for c in r['children']:
            if c['activation'] is None:
                require(c['trace']['status'] == 'IN_CHECK_EVAL_NOT_AVAILABLE', 'MISSING_REASON')
                counts['missing_children'] += 1
                states.append(None)
            else:
                require(c['trace']['status'] == 'DIRECT_STATIC_TRACE_OK', 'TRACE_STATUS')
                s = inspect_activation(c['activation'], groups)
                require(s['turn'] == int(r['mover_white']), 'CHILD_TURN')
                counts['verified_children'] += 1
                buckets[str(s['bucket'])] += 1
                states.append(s)
        if any(s is None for s in states):
            counts['missing_pairs'] += 1
            continue
        d = contrast(*states)
        counts['same_bucket_pairs' if d['buckets'][0] == d['buckets'][1] else 'cross_bucket_pairs'] += 1
        rows.append(dict(case=r['case'], family=r['family'], split=r['split'], pair=r['pair'], **d))
    require(counts['missing_children'] == data['missing_children'], 'MISSING_COUNT')
    return dict(counts=dict(counts), bucket_counts=dict(buckets), rows=rows)

def run(native_b, native_c, readout):
    b, bsha = load(native_b, 'b')
    c, csha = load(native_c, 'c')
    h, hsha = load(readout, 'readout')
    require(b['schema'] == 'c3x-r82b-native-activation-v1' and c['schema'] == 'c3x-r82c-native-activation-v1' and h['schema'] == 'c3x-r83b-native-affine-probe-v1', 'SCHEMA')
    require(h['native_sha'] == bsha and h['candidate_sha'] == b['candidate_sha'], 'READOUT_LINEAGE')
    require(b['original_sha'] == c['original_sha'] and b['patched_sha'] == c['patched_sha'], 'INSTRUMENT_LINEAGE')
    rb, rc = audit(b, h['groups']), audit(c, h['groups'])
    require(rb['bucket_counts'] == {k:g['archived_children_exact'] for k,g in h['groups'].items()}, 'BASIS_COVERAGE')
    require(not ({r['case'] for r in b['records']} & {r['case'] for r in c['records']}), 'CASE_OVERLAP')
    return dict(schema='c3x-sf16-inspector-v1', source=SOURCE, network=NETWORK, input_members_sha256={'b':bsha,'c':csha,'readout':hsha}, cohorts={'b':rb,'c':rc}, scope='archived static trace arithmetic, child-side-to-move raw units; not full NNUE reconstruction, a new engine run, legal replay, cross-bucket causal attribution or search explanation')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('native_b'); p.add_argument('native_c'); p.add_argument('readout')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    report = run(a.native_b, a.native_c, a.readout)
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(json.dumps({k:v['counts'] for k,v in report['cohorts'].items()}, sort_keys=True))

if __name__ == '__main__':
    main()
