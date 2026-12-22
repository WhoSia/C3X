"""Is the H4 cost of freeze_intervention.py specific to refreshing?

Preregistered 2026-12-23 (Claude) after the first freeze_intervention run and
before any search made by this file. Known when writing: H4 = -9.5 cp per
changed move (interval -18.7..-1.4, 151 roots), median 0, driven by the tail.
H4 had no control arm, and its referee is the engine that chose the BASE move,
so a generic penalty for any changed move would look the same.

Data: the sealed first result (SHA-256 below), all arms, same 576 roots and
families. For arm a and root r, c_a(r) = cp(move of a) - cp(move of BASE) at
`go depth 20 searchmoves m`, 0 if the move is the same, each side clipped to
+-1000 (mate and bound rule as in freeze_intervention). Averages run over all
roots, so arms that change more moves are not favoured by selection.
Referee A: clean engine. Referee B: the instrumented engine in arm REFRESH,
which has the opposite affinity.

Gates (failure -> HOLD): A1 referee A reproduces every stored H4 score;
A2 SHAM, a seeded random other legal move on the first 150 roots, has
an A interval entirely below -5 cp (the referee can see bad moves).

  R1 c(REFRESH) - mean c(PLUS, MINUS), referee A. Interval excludes 0:
     SUPPORTED (specific to refresh); inside (-1.25, 1.25): EQUIVALENT; else
     INCONCLUSIVE. 1.25 cp is half of H4 spread over all roots.
  R2 the same against mean c(PERM1..3).
  R3 c(REFRESH), referee B. Interval below 0: H4 SURVIVES the swap; above 0:
     REVERSED; else NOT_CONFIRMED.
  R4 mean c(PLUS, MINUS), referee A. Interval excludes 0: SUPPORTED (a changed
     move costs under A whatever changed it); else as R1.
If R1 is not SUPPORTED or R3 is not SURVIVES, the H4 verdict is not to be
quoted as "refreshing makes the engine worse". Intervals as before.
"""
import argparse
import hashlib
import json
import random
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import capture_outer_native as C
import freeze_intervention as F
from harness.c3x_rule_oracle import Board, legal, uci
from inspector import require

SEALED = '3a72c4e9d43a2e178ef06ab697d417171c889562474b1a2c4fdd3165b5d0ab18'
TESTED = tuple(a for a in F.ARMS if a not in ('BASE', 'ZERO', 'LEAK'))
SHAM_ROOTS = 150


def sham(fen, base, seed):
    others = sorted(x for x in map(uci, legal(Board.parse(fen))) if x != base)
    return random.Random(seed).choice(others) if others else None


def costs(roots, scores, referee, arm):
    """c_a per root; scores maps (referee, root index, move) to a UCI score."""
    out = []
    for i, r in enumerate(roots):
        a, b = r[arm], r['BASE']
        out.append(0 if a == b else F.cp(scores[referee, i, a]) - F.cp(scores[referee, i, b]))
    return out


def decide(roots, scores):
    fam = [r['family'] for r in roots]
    c = {(ref, a): costs(roots, scores, ref, a) for ref in 'AB' for a in TESTED}
    mean = lambda ref, arms: [sum(x) / len(arms) for x in zip(*(c[ref, a] for a in arms))]
    minus = lambda x, y: [p - q for p, q in zip(x, y)]
    s = [i for i in range(min(SHAM_ROOTS, len(roots))) if roots[i]['SHAM']]
    fake = F.interval([F.cp(scores['A', i, roots[i]['SHAM']]) - F.cp(scores['A', i, roots[i]['BASE']]) for i in s], [fam[i] for i in s])
    bad = sum(scores['A', i, r[a]] != old for i, r in enumerate(roots) if r['stored'] for a, old in zip(('REFRESH', 'BASE'), r['stored']))
    gates = {'A1': {'mismatches': bad, 'pass': bad == 0}, 'A2': {**fake, 'pass': fake['high'] < -5}}
    r3 = F.interval(c['B', 'REFRESH'], fam)
    r3['status'] = 'SURVIVES' if r3['high'] < 0 else 'REVERSED' if r3['low'] > 0 else 'NOT_CONFIRMED'
    v = {'R1': F.two_sided(F.interval(minus(c['A', 'REFRESH'], mean('A', F.BUMPS)), fam), 1.25),
         'R2': F.two_sided(F.interval(minus(c['A', 'REFRESH'], mean('A', F.PERMS)), fam), 1.25),
         'R3': r3, 'R4': F.two_sided(F.interval(mean('A', F.BUMPS), fam), 1.25)}
    if not all(g['pass'] for g in gates.values()):
        for x in v.values():
            x['status'] = 'HOLD'
    arms = {f'{ref}:{a}': {**F.interval(x, fam), 'changed': sum(r[a] != r['BASE'] for r in roots)} for (ref, a), x in c.items()}
    return {'gates': gates, 'verdicts': v, 'arms': arms}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('source', type=Path); p.add_argument('net', type=Path); p.add_argument('sealed', type=Path)
    p.add_argument('--output', type=Path, required=True); p.add_argument('--jobs', type=int, default=2)
    a = p.parse_args()
    raw = a.sealed.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SEALED, 'SEALED_RESULT')
    roots = []
    for i, r in enumerate(json.loads(raw)['per_root']):
        roots.append({'fen': r['fen'], 'family': r['family'], 'stored': r.get('referee'), **{k: r[k]['best'] for k in ('BASE',) + TESTED},
                      'SHAM': sham(r['fen'], r['BASE']['best'], i) if i < SHAM_ROOTS else None})
    jobs = set()
    for i, r in enumerate(roots):
        changed = {r[k] for k in TESTED} - {r['BASE']}
        for m in changed | ({r['BASE']} if changed else set()):
            jobs |= {('A', i, m), ('B', i, m)}
        if r['SHAM']:
            jobs |= {('A', i, r['SHAM']), ('A', i, r['BASE'])}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / 'x').mkdir(); (work / 'clean').mkdir()
        exe = {'B': C.build(a.source, a.net, work / 'x', F.EDITS, F.BODY), 'A': C.build(a.source, a.net, work / 'clean', {}, '')}

        def one(job):
            ref, i, m = job
            d = F.go(exe[ref], roots[i]['fen'], 'REFRESH' if ref == 'B' else None, F.REFEREE, m, work / f'{i}-{m}')['depths']
            return job, d[max(d)][1], max(d)
        with ThreadPoolExecutor(a.jobs) as pool:
            done = list(pool.map(one, sorted(jobs)))
    scores = {j: s for j, s, _ in done}
    result = {'schema': 'c3x-freeze-referee-v1', 'sealed': SEALED, 'searches': len(done), 'min_depth': min(d for _, _, d in done), **decide(roots, scores)}
    print(json.dumps(result, indent=1))
    result.update(roots=roots, scores=[[*j, s, d] for j, s, d in done])
    with a.output.open('x', encoding='utf-8') as f:
        json.dump(result, f, sort_keys=True); f.write('\n')


if __name__ == '__main__':
    main()
