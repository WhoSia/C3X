"""Fresh roots, full history, neutral referee: does refreshing cost quality?

Preregistered 2026-12-23 (Claude) before any search on these roots.

Background. freeze_referee.py left one question open: on 576 exposed roots
without history, REFRESH minus the minimal perturbation was -2.6 cp per root
under the engine that chose the BASE move (R1) and REFRESH alone was -2.0 cp,
interval touching 0, under the refreshing engine (R3). Both referees are SF16
and share an affinity with one arm. Here the roots are new, carry their game
history, and the primary referee is another engine and network.

Data (frozen): twic1665g.zip, SHA-256 below (private: personal-use licence,
so no moves or positions are published). Eligible game: standard start, no
parse error, >= 24 plies, distinct move text. One root per game: the position
before ply p = 16 + h mod (plies - 16), h = SHA-256(SEED | moves), if it has
>= 2 legal moves, its FEN (4 fields) is new and is not an R82B/R82C root.
Games in order of SHA-256; the first 2400. Family = White player. Previously
unused for this question; other C3X work has used this file.

Size: root standard deviation of the R1 contrast was 28.9 cp, so 2400 roots
give a standard error near 0.6 cp and about 90% power at 2 cp (5% two-sided).
No interim look; every root is run, then analysed once.

Searches: every one gets start position plus moves. Arms at depth 14 as in
freeze_intervention (SF16, Threads 1, Hash 16): BASE, REFRESH, PLUS, MINUS,
PERM1; CLEAN and ZERO on the first 300 roots, LEAK on the first 40. Also
NOHIST: BASE from the bare FEN. Referees, `go depth 20 searchmoves m`:
  C Stockfish 17.1 with its own networks (primary; not an arm's engine)
  A clean SF16 (chose BASE)      B SF16 in arm REFRESH (chose REFRESH)
c_a(r) = cp(move of a) - cp(move of BASE), 0 if equal, clipped as before.

Gates (failure -> HOLD): G1 bench of all engines; G2 CLEAN = BASE = ZERO at
every depth with ZERO writes; G3 TT raw share >= .99 in every arm, LEAK below;
G4 PLUS changes node counts in >= .5 of roots; G5 for each referee, a seeded
random legal move on the first 150 roots has an interval entirely below -5 cp.
Roots missing depth 14 in any arm are excluded and counted.

  P  c(REFRESH) - mean c(PLUS, MINUS), referee C. Interval below 0: COST;
     above 0: GAIN; inside (-2, 2): BELOW_2CP; else INCONCLUSIVE.
  R1 the same under A.   R3 c(REFRESH) under B.   Same labels; secondary.
  Q  q(REFRESH) - q(PERM1), share of changed moves: inside (-.05, .05)
     EQUIVALENT; interval excludes 0: SUPPORTED; else INCONCLUSIVE.
"Refreshing lowers move quality" may be claimed only if P is COST, whatever
R1 and R3 say. If P is not COST, the earlier H4/R1/R2 cost stays unconfirmed.
Descriptive: q of each arm and NOHIST; c(D12), the BASE move at depth 12,
under C, to express any cost in plies; P by |BASE score|; P on roots with
halfmove clock > 0. Intervals: 10,000 family bootstrap draws, as before.

Scope: SF16 at depth 14 on games from one week, mostly online blitz. Not Elo.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.pgn

import capture_outer_native as C
import freeze_intervention as F
from freeze_referee import sham
from inspector import require

SEED, ROOTS = 'C3X-freeze-fresh-20261223', 2400
TWIC = '23097bbf152d9afed810890456027ce639719f7a4ef4c723898730d391b347b3'
SF17, BENCH17 = '03e27488f3d21d8ff4dbf3065603afa21dbd0ef3', 2030154
NETS17 = {'nn-1c0000000000.nnue': '1c0000000000a67d629999d932d0c373f7450ce43cd12d0562868f4eaf9ae2ad',
          'nn-37f18f62d772.nnue': '37f18f62d772f3107e1d6aaca3898c130c3c86f2ab63e6555fbbca20635a899d'}
ARMS = ('BASE', 'REFRESH', 'PLUS', 'MINUS', 'PERM1')
FIRST = {'CLEAN': 300, 'ZERO': 300, 'LEAK': 40, 'SHAM': 150}
sha = lambda b: hashlib.sha256(b).hexdigest()
fen4 = lambda fen: ' '.join(fen.split()[:4])


def games(stream):
    while (g := chess.pgn.read_game(stream)) is not None:
        if not g.errors and 'FEN' not in g.headers and g.headers.get('Variant', 'Standard') in ('Standard', 'Chess'):
            yield g.headers.get('White', '?').strip().lower(), [m.uci() for m in g.mainline_moves()]


def select(rows, exposed, n):
    """Outcome-blind roots; rows are (white, uci moves)."""
    keyed = {sha(f'{SEED}|{" ".join(m)}'.encode()): (w, m) for w, m in rows if len(m) >= 24}
    seen, out = set(exposed), []
    for key in sorted(keyed):
        white, moves = keyed[key]
        p = 16 + int(key, 16) % (len(moves) - 16)
        b = chess.Board()
        for m in moves[:p]:
            b.push_uci(m)
        if b.legal_moves.count() < 2 or fen4(b.fen()) in seen:
            continue
        seen.add(fen4(b.fen()))
        out.append({'case': key, 'family': white, 'fen': b.fen(), 'clock': b.halfmove_clock,
                    'history': f'{chess.STARTING_FEN} moves {" ".join(moves[:p])}'})
        if len(out) == n:
            return out
    raise ValueError('COHORT_SIZE')


def build17(src, nets, work):
    head = subprocess.run(['git', '-C', str(src), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(['git', '-C', str(src), 'status', '--porcelain', '-uno'], capture_output=True, text=True).stdout
    require(head == SF17 and not dirty, 'SF17_SOURCE')
    shutil.copytree(src, work, ignore=shutil.ignore_patterns('.git'), dirs_exist_ok=True)
    for name, digest in NETS17.items():
        raw = (Path(nets) / name).read_bytes()
        require(sha(raw) == digest, 'NETWORK17_SHA')
        (work / 'src' / name).write_bytes(raw)
    r = subprocess.run(['make', '-j2', 'build', 'ARCH=x86-64-avx2', 'COMP=gcc'], cwd=work / 'src', capture_output=True, text=True)
    require(r.returncode == 0, 'BUILD17 ' + r.stderr[-1500:])
    bench = subprocess.run([str(work / 'src/stockfish'), 'bench'], capture_output=True, text=True).stderr
    require(int(re.search(r'Nodes searched\s*:\s*(\d+)', bench).group(1)) == BENCH17, 'BENCH17')
    return work / 'src/stockfish'


def run(i, root, exe, work):
    """All searches of one root. exe: X instrumented, A clean, C neutral."""
    r = {**root, 'index': i, 'referee': {}}
    for arm in ('CLEAN',) + ARMS + ('ZERO', 'LEAK'):
        if i < FIRST.get(arm, ROOTS):
            r[arm] = F.go(exe['A'], root['history']) if arm == 'CLEAN' else F.go(exe['X'], root['history'], arm, log=work / f'{i}-{arm}')
            r[arm].pop('table')
            if arm not in ('CLEAN', 'BASE', 'ZERO'):
                r[arm]['depths'] = {d: v for d, v in r[arm]['depths'].items() if d == F.DEPTH}
    r['NOHIST'] = F.go(exe['X'], root['fen'], 'BASE', log=work / f'{i}-N')['best']
    r['excluded'] = any(F.DEPTH not in r[a]['depths'] for a in ARMS)
    if r['excluded']:
        return r
    base = r['BASE']['best']
    r['D12'] = r['BASE']['depths'].get(12, [base])[0]
    r['SHAM'] = sham(root['fen'], base, i) if i < FIRST['SHAM'] else None
    moved = {r[a]['best'] for a in ARMS} | ({r['SHAM']} if r['SHAM'] else set())
    for ref in 'CAB':
        want = moved | ({r['D12']} if ref == 'C' else set())
        if want != {base}:
            for m in sorted(want | {base}):
                d = F.go(exe['X' if ref == 'B' else ref], root['history'], 'REFRESH' if ref == 'B' else None,
                         F.REFEREE, m, work / f'{i}-r')['depths']
                r['referee'][f'{ref}:{m}'] = d[max(d)][1]
    return r


def label(ci, margin=2):
    ci['status'] = ('COST' if ci['high'] < 0 else 'GAIN' if ci['low'] > 0 else
                    f'BELOW_{margin}CP' if -margin < ci['low'] and ci['high'] < margin else 'INCONCLUSIVE')
    return ci


def decide(rows):
    kept = [r for r in rows if not r['excluded']]
    fam = [r['family'] for r in kept]
    base = lambda r: r['BASE']['best']
    score = lambda r, ref, m: F.cp(r['referee'][f'{ref}:{m}'])
    c = lambda r, ref, m: 0 if m == base(r) else score(r, ref, m) - score(r, ref, base(r))
    floor = lambda r, ref: (c(r, ref, r['PLUS']['best']) + c(r, ref, r['MINUS']['best'])) / 2
    contrast = lambda rs, ref: F.interval([c(r, ref, r['REFRESH']['best']) - floor(r, ref) for r in rs], [r['family'] for r in rs])
    at = lambda r, a: r[a]['depths'][F.DEPTH]
    first = [r for r in kept if 'ZERO' in r]
    bad = sum(not (r['CLEAN']['depths'] == r['BASE']['depths'] == r['ZERO']['depths']
                   and r['CLEAN']['best'] == base(r) == r['ZERO']['best']) for r in first)
    tt = {}
    for a in ARMS + ('ZERO', 'LEAK'):
        n = [F.share(r[a]) for r in kept if a in r]
        tt[a] = sum(x for x, _ in n) / max(1, sum(y for _, y in n))
    reach = sum(at(r, 'PLUS')[2] != at(r, 'BASE')[2] for r in kept) / len(kept)
    fake = {}
    for ref in 'CAB':
        s = [r for r in kept if r.get('SHAM')]
        fake[ref] = F.interval([c(r, ref, r['SHAM']) for r in s], [r['family'] for r in s])
    gates = {'G2': {'mismatched': bad, 'roots': len(first), 'pass': bad == 0 and sum(r['ZERO']['counts']['applied'] for r in first) > 0},
             'G3': {'raw_share': tt, 'pass': all(v >= .99 for a, v in tt.items() if a != 'LEAK') and tt['LEAK'] < .99},
             'G4': {'plus_changes_nodes': reach, 'pass': reach >= .5},
             'G5': {'sham': fake, 'pass': all(x['high'] < -5 for x in fake.values())}}
    q = {a: [float(r[a]['best'] != base(r)) for r in kept] for a in ARMS[1:]}
    v = {'P': label(contrast(kept, 'C')), 'R1': label(contrast(kept, 'A')),
         'R3': label(F.interval([c(r, 'B', r['REFRESH']['best']) for r in kept], fam)),
         'Q': F.two_sided(F.interval([x - y for x, y in zip(q['REFRESH'], q['PERM1'])], fam), .05)}
    if not all(g['pass'] for g in gates.values()):
        for x in v.values():
            x['status'] = 'HOLD'
    size = lambda r: abs(F.cp(at(r, 'BASE')[1]))
    groups = {'<100': [r for r in kept if size(r) < 100], '100-299': [r for r in kept if 100 <= size(r) < 300],
              '>=300': [r for r in kept if size(r) >= 300], 'clock>0': [r for r in kept if r['clock'] > 0]}
    q['NOHIST'] = [float(r['NOHIST'] != base(r)) for r in kept]
    return {'roots': len(rows), 'excluded': len(rows) - len(kept), 'gates': gates, 'verdicts': v, 'descriptive': {
        'moved': {a: F.interval(x, fam) for a, x in q.items()},
        'cost': {f'{ref}:{a}': F.interval([c(r, ref, r[a]['best']) for r in kept], fam) for ref in 'CAB' for a in ARMS[1:]},
        'C:D12': F.interval([c(r, 'C', r['D12']) for r in kept], fam),
        'P_by_group': {k: contrast(g, 'C') for k, g in groups.items() if g}}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('source', 'net', 'source17', 'nets17', 'twic', 'archives', 'work'):
        p.add_argument(name, type=Path)
    p.add_argument('--jobs', type=int, default=2)
    a = p.parse_args()
    raw = a.twic.read_bytes()
    require(sha(raw) == TWIC, 'TWIC_SHA')
    text = zipfile.ZipFile(io.BytesIO(raw)).read('twic1665.pgn').decode('latin-1')
    roots = select(games(io.StringIO(text)), {fen4(r['fen']) for r in F.cohort(a.archives)}, ROOTS)
    print('cohort', sha('\n'.join(r['case'] + r['fen'] for r in roots).encode()), len({r['family'] for r in roots}), flush=True)
    for d in 'xan':
        (a.work / d).mkdir(parents=True)
    exe = {'X': C.build(a.source, a.net, a.work / 'x', F.EDITS, F.BODY), 'A': C.build(a.source, a.net, a.work / 'a', {}, ''),
           'C': build17(a.source17, a.nets17, a.work / 'n')}
    with (a.work / 'rows.jsonl').open('x', encoding='utf-8') as f, ThreadPoolExecutor(a.jobs) as pool:
        rows = []
        for r in pool.map(lambda i: run(i, roots[i], exe, a.work), range(ROOTS)):
            rows.append(r)
            f.write(json.dumps(r, sort_keys=True) + '\n'); f.flush()
    result = {'schema': 'c3x-freeze-fresh-v1', 'engine_sha256': {k: sha(e.read_bytes()) for k, e in exe.items()}, **decide(rows)}
    (a.work / 'result.json').write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
