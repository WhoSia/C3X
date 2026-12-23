"""Do the ac1 channel interventions change more decisions than a unit nudge?

Preregistered 2026-12-23 (Claude) before any search made by this file.

Background. The 2026-12-07 scoped search replaced ac1 channels of one root
child and counted best-move changes at 40k nodes: joint 5, full 2 of 26
reached directions, matched 1 of 22, on 15 roots, with a zero-dose sham as the
only control. Such an intervention equals a shift of that child's positional
output by one signed raw amount D (116/116 arms). Later work showed that tiny
changes of static evals also flip decisions, so the counts need a floor.

Searches: harness/c3x_c40_scoped_search_patch.search with the scalar-control
patch, unchanged: SF16, two searchmoves, MultiPV 2, Threads 1, Hash 16, full
game history, fresh process; 30k, 40k and 50k nodes. For direction i (dose
applied to child i) and channel arm a in joint, full, matched (matched is
absent where the original design had none):
  a       D_a, the shift made by the archived channel design
  NEG_a   -D_a (the dose the design gives to the other child)
  PERM_a  the D_a of another root: next root, in hash order, of another family
          that has the arm; same direction index
  UP/DOWN +16 / -16 raw, one internal unit before scaling
  ZERO    0 through the write path, 40k only
A direction is reached if the hook fires in ZERO. Only reached directions
count. q40 = best move differs from the untouched search at 40k. stable = the
untouched best move is the same at all three budgets and the arm picks the
other move at all three. Outcomes are averaged over directions, then roots.

Data: every R82B root with both children in one bucket and a valid design
(315). The 15 roots of the sealed result (ZIP 8c02c629) are HISTORICAL; the
other roots are the MAIN set. All were exposed to earlier concept work.
Roots whose report lacks both candidates are excluded and counted.

Gates (failure -> HOLD): G1 bench of the patched engine; G2 the sealed 15 base
searches and every sealed arm are reproduced (best, both rows, hit shifts);
G3 ZERO equals the untouched search on every root; G4 within a direction the
hook fires at 40k for all arms or for none.

MAIN verdicts per arm a, 95% intervals from 10,000 family bootstrap draws:
  FLOOR  q40(a) - mean q40(UP, DOWN). Low end above 0: ABOVE_FLOOR; high end
         below .05: NOT_ABOVE_FLOOR; else INCONCLUSIVE.
  STABLE the same with stable.
  OWNER  q40(a) - q40(PERM_a). Excludes 0: SUPPORTED; inside (-.05, .05):
         EQUIVALENT; else INCONCLUSIVE.
  SIGN   q40(a) - q40(NEG_a), as OWNER.
HISTORICAL verdict per arm: root sums of changed(a) - mean changed(UP, DOWN);
exact one-sided sign-flip test over roots; p < .05: ABOVE_FLOOR, else
NOT_DISTINGUISHABLE. No multiplicity correction; three arms, stated as such.
Descriptive: q40 by |D| band and by baseline stratum.

An ABOVE_FLOOR arm shows only that a larger shift flips more decisions. No
result here can identify channels: at equal D the searches are identical.
"""
import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import capture_outer_native as C
import freeze_intervention as F
from inspector import require

SEALED = '8c02c629fbf39202d8dd5785596f395dc9ab0ce839cadd6df7ed47df9dc743f6'
CHANNEL, UNIT, BUDGETS = ('joint', 'full', 'matched'), 16, (30000, 40000, 50000)
MAIN_BUDGET = 40000
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()


def cohort(native_zip, readout_zip):
    import chess
    from c3x_c40_native_reciprocal_patch import inputs, source_history
    from c3x_reciprocal_patch import design, dot
    native, readout, source = inputs(native_zip, readout_zip)
    out = []
    for row in native['records']:
        a, b = (x.get('activation') for x in row['children'])
        if not a or not b or a['meta'][0] != b['meta'][0] or str(a['meta'][0]) not in readout['groups']:
            continue
        weights = readout['groups'][str(a['meta'][0])]['weights']
        plan = design(a['ac1'], b['ac1'], weights, row['case'])
        if plan is None:
            continue
        history = source_history(row, source[row['case']])
        board = chess.Board()
        for m in history:
            board.push_uci(m)
        targets = []
        for m in row['pair']:
            child = board.copy(stack=True)
            child.push_uci(m)
            targets.append(child.fen(en_passant='legal'))
        out.append({'case': row['case'], 'family': row['family'], 'pair': row['pair'], 'history': history, 'targets': targets,
                    'dose': {k: dot(weights, plan['deltas'][k]) for k in CHANNEL if k in plan['deltas']}})
    return out


def doses(roots):
    """Signed raw shift per root, direction and arm."""
    order = sorted(range(len(roots)), key=lambda i: sha('floor|' + roots[i]['case']))
    donor = {}
    for a in CHANNEL:
        have = [i for i in order if a in roots[i]['dose']]
        for p, i in enumerate(have):
            donor[i, a] = next(j for j in have[p + 1:] + have[:p] if roots[j]['family'] != roots[i]['family'])
    out = []
    for i, r in enumerate(roots):
        two = []
        for sign in (1, -1):
            d = {'ZERO': 0, 'UP': UNIT, 'DOWN': -UNIT}
            for a, v in r['dose'].items():
                d |= {a: sign * v, 'NEG_' + a: -sign * v, 'PERM_' + a: sign * roots[donor[i, a]]['dose'][a]}
            two.append(d)
        out.append(two)
    return out


def run(root, plan, exe):
    import chess
    from c3x_c40_scoped_search_patch import search, signature
    board = chess.Board()
    for m in root['history']:
        board.push_uci(m)
    cache = {}

    def go(nodes, i=None, dose=None):
        key = nodes, i, dose
        if key not in cache:
            r = search(str(exe), board, root['history'], root['pair'], None if i is None else root['targets'][i], nodes=nodes, scalar_delta=dose)
            cache[key] = {'best': r['best'], 'rows': signature(r)[1], 'shifts': [b - a for a, b in r['hits']]}
        return cache[key]
    out = {k: root[k] for k in ('case', 'family', 'pair', 'dose')}
    try:
        out['base'] = {str(n): go(n) for n in BUDGETS}
        out['directions'] = [{a: {'dose': d, **{str(n): go(n, i, d) for n in ((MAIN_BUDGET,) if a == 'ZERO' else BUDGETS)}}
                              for a, d in arms.items()} for i, arms in enumerate(plan)]
    except ValueError as e:
        out['excluded'] = str(e)
    return out


def reproduce(rows, sealed):
    """Sealed records that differ from ours; rows need the archived arms only."""
    by, bad, arms = {r['case']: r for r in rows}, [], 0
    for old in sealed['records']:
        r = by[old['case']]
        same = lambda new, x: new['best'] == x['best'] and new['rows'] == x['rows'] and new['shifts'] == [b - a for a, b in x['hits']]
        if 'excluded' in r or not same(r['base'][str(MAIN_BUDGET)], old['original']):
            bad.append(old['case'] + ':base')
            continue
        for d, new in zip(old['directions'], r['directions']):
            for name, report in d['arms'].items():
                arms += 1
                if not same(new['ZERO' if name == 'sham' else name][str(MAIN_BUDGET)], report):
                    bad.append(f"{old['case']}:{d['candidate']}:{name}")
    return bad, arms


def outcome(r, d, arm, kind):
    x = r['directions'][d][arm]
    changed = [x[str(n)]['best'] != r['base'][str(n)]['best'] for n in BUDGETS] if kind == 'stable' else None
    if kind == 'stable':
        return float(all(changed) and len({b['best'] for b in r['base'].values()}) == 1)
    return float(x[str(MAIN_BUDGET)]['best'] != r['base'][str(MAIN_BUDGET)]['best'])


def reached(r, d):
    return bool(r['directions'][d]['ZERO'][str(MAIN_BUDGET)]['shifts'])


def pairs(rows, arm, controls, kind='q40'):
    """Per root: (difference summed over usable directions, their number)."""
    out = []
    for r in rows:
        use = [d for d in (0, 1) if reached(r, d) and arm in r['directions'][d]]
        if use:
            out.append((r['family'], sum(outcome(r, d, arm, kind) - sum(outcome(r, d, c, kind) for c in controls) / len(controls) for d in use), len(use)))
    return out


def signflip(values):
    """Exact one-sided p of the sum under random signs of the nonzero values."""
    v = [round(2 * x) for x in values if x]
    dist = {0: 1}
    for x in v:
        nxt = {}
        for s, n in dist.items():
            for y in (s + x, s - x):
                nxt[y] = nxt.get(y, 0) + n
        dist = nxt
    return sum(n for s, n in dist.items() if s >= sum(v)) / 2 ** len(v)


def stratum(r):
    rows = r['base'][str(MAIN_BUDGET)]['rows']
    if any(x['kind'] != 'cp' or x['bound'] != 'none' for x in rows) or rows[0]['depth'] != rows[1]['depth']:
        return 'censored'
    if any(abs(x['score']) >= 1000 for x in rows):
        return 'decided'
    return 'moderate' if abs(rows[0]['score'] - rows[1]['score']) >= 10 else 'gap<10'


def analyze(rows, sealed):
    kept = [r for r in rows if 'excluded' not in r]
    bad, arms = reproduce(rows, sealed)
    zero = sum(d['ZERO'][str(MAIN_BUDGET)][k] != r['base'][str(MAIN_BUDGET)][k] for r in kept for d in r['directions'] for k in ('best', 'rows'))
    split = sum(len({bool(x[str(MAIN_BUDGET)]['shifts']) for x in d.values()}) != 1 for r in kept for d in r['directions'])
    gates = {'G2': {'arms': arms, 'mismatched': bad, 'pass': not bad and arms > 0}, 'G3': {'mismatched': zero, 'pass': zero == 0},
             'G4': {'split_directions': split, 'pass': split == 0}}
    old = {r['case'] for r in sealed['records']}
    sets = {'MAIN': [r for r in kept if r['case'] not in old], 'HISTORICAL': [r for r in kept if r['case'] in old]}
    mean = lambda p: F.interval([s / n for _, s, n in p], [f for f, _, _ in p])
    floor, verdicts, historical = ('UP', 'DOWN'), {}, {}
    for a in CHANNEL:
        v = {'FLOOR': mean(pairs(sets['MAIN'], a, floor)), 'STABLE': mean(pairs(sets['MAIN'], a, floor, 'stable')),
             'OWNER': F.two_sided(mean(pairs(sets['MAIN'], a, ('PERM_' + a,))), .05), 'SIGN': F.two_sided(mean(pairs(sets['MAIN'], a, ('NEG_' + a,))), .05)}
        for k in ('FLOOR', 'STABLE'):
            v[k]['status'] = 'ABOVE_FLOOR' if v[k]['low'] > 0 else 'NOT_ABOVE_FLOOR' if v[k]['high'] < .05 else 'INCONCLUSIVE'
        verdicts[a] = v
        p = signflip([s for _, s, _ in pairs(sets['HISTORICAL'], a, floor)])
        historical[a] = {'p': p, 'status': 'ABOVE_FLOOR' if p < .05 else 'NOT_DISTINGUISHABLE'}
    if not all(g['pass'] for g in gates.values()):
        for v in [x for a in verdicts.values() for x in a.values()] + list(historical.values()):
            v['status'] = 'HOLD'
    names = floor + tuple(p + a for a in CHANNEL for p in ('', 'NEG_', 'PERM_'))

    def count(rs, arm, kind):
        x = [outcome(r, d, arm, kind) for r in rs for d in (0, 1) if reached(r, d) and arm in r['directions'][d]]
        return [int(sum(x)), len(x)]
    bands = {}
    for lo, hi in ((0, 128), (128, 512), (512, 2048), (2048, 10**6)):
        x = [outcome(r, d, a, 'q40') for r in sets['MAIN'] for d in (0, 1) if reached(r, d) for a in names
             if a in r['directions'][d] and lo <= abs(r['directions'][d][a]['dose']) < hi]
        bands[f'{lo}-{hi}'] = [int(sum(x)), len(x)]
    strata = {s: {a: count([r for r in sets['MAIN'] if stratum(r) == s], a, 'q40') for a in names} for s in ('moderate', 'gap<10', 'decided', 'censored')}
    return {'roots': len(rows), 'excluded': [[r['case'], r['excluded']] for r in rows if 'excluded' in r], 'gates': gates,
            'main': verdicts, 'historical': historical,
            'counts': {s: {k: {a: count(rs, a, k) for a in names} for k in ('q40', 'stable')} for s, rs in sets.items()},
            'by_abs_dose': bands, 'by_stratum': strata}


def scalar_edits(source):
    """The committed scalar-control patch as one whole-file edit."""
    from c3x_c40_patch_scalar_control import patch
    name = 'nnue/evaluate_nnue.cpp'
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'src' / name
        copy.parent.mkdir(parents=True)
        shutil.copy2(Path(source) / 'src' / name, copy)
        old = copy.read_text()
        patch(tmp)
        return {name: [(old, copy.read_text())]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('source', 'net', 'native_zip', 'readout_zip', 'sealed', 'work'):
        p.add_argument(name, type=Path)
    p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--smoke', type=int, help='first N HISTORICAL roots only; prints gates, never outcomes')
    a = p.parse_args()
    raw = a.sealed.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SEALED, 'SEALED_RESULT')
    sealed = json.loads(zipfile.ZipFile(a.sealed).read('scoped-search.json'))
    roots = cohort(a.native_zip, a.readout_zip)
    require(len(roots) == 315, 'COHORT')
    plan = doses(roots)
    todo = list(range(len(roots)))
    if a.smoke:
        sealed['records'] = sealed['records'][:a.smoke]
        todo = [i for i in todo if roots[i]['case'] in {r['case'] for r in sealed['records']}]
    (a.work / 'x').mkdir(parents=True)
    exe = C.build(a.source, a.net, a.work / 'x', scalar_edits(a.source), '')
    with (a.work / 'rows.jsonl').open('x', encoding='utf-8') as f, ThreadPoolExecutor(a.jobs) as pool:
        rows = []
        for r in pool.map(lambda i: run(roots[i], plan[i], exe), todo):
            rows.append(r)
            f.write(json.dumps(r, sort_keys=True) + '\n'); f.flush()
    if a.smoke:
        print(json.dumps({'status': 'NOT_A_RESULT', 'reproduction': reproduce(rows, sealed), 'excluded': sum('excluded' in r for r in rows)}))
        return
    result = {'schema': 'c3x-channel-flip-floor-v1', 'engine_sha256': hashlib.sha256(exe.read_bytes()).hexdigest(), **analyze(rows, sealed)}
    (a.work / 'result.json').write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
