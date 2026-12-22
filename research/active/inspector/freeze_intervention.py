"""Intervene on the frozen root-child static evals of a real SF16 search.

Preregistered 2026-12-23 (Claude) before first execution.

Background. capture_outer_native.py showed that every root child's static eval
is computed once, at iteration 1 with iteration-1 optimism, and then read back
from the TT. Reading a value is not evidence that it matters. Here the value
is replaced where it is consumed (ply 1, search and qsearch, TT hits) and the
decision, score and node count are compared with the untouched search.

Intervention. After optimism is set in each iteration (and PV line), evaluate()
is run on every root child not in check: now_i. raw_i is the eval last read or
computed at ply 1 for that child; delta_i = now_i - raw_i; m = lower median of
delta over siblings. Only the value used changes: TT saves at ply 1 keep the
raw eval, so doses do not accumulate. Node counters are restored.
  BASE table computed, value unchanged     ZERO raw_i + 0 through the write path
  REFRESH now_i (full refresh)             COMMON raw_i + m (constant shift)
  RESIDUAL now_i - m (sibling part only)
  PERM1..3 raw_i + delta_pi(i), pi a fixed seeded permutation of the siblings:
           same multiset of doses as REFRESH, wrong owner
  PLUS, MINUS raw_i + 1, raw_i - 1 (minimal perturbation; search is chaotic,
           so any change of input moves some decisions)
  LEAK PLUS, but the changed value is saved to the TT (mutant of the harness)

Data (frozen): all 576 roots of the hash-locked R82B/R82C archives (game
positions, FEN only, so no repetition history). Exposed for concept work, not
for this question. Threads 1, Hash 16, MultiPV 1, ucinewgame, go depth 14.
Unit: root; uncertainty: 10,000 bootstrap draws of locked families, seed 0,
percentile 95% interval. Any root failing to finish depth 14 with a legal move
is reported and excluded from every arm.

Gates (any failure -> HOLD, no verdict):
  G1 bench of the instrumented binary = 2,593,605 with the table code active;
  G2 clean engine = BASE = ZERO on every root: move, score and nodes at every
     depth 1..14 (positive equivalence);
  G3 at ply 1 the TT returns the recorded raw eval in >= 99% of reads in each
     arm except LEAK, and LEAK (first 40 roots) must fall below 99%;
  G4 PLUS changes the node count at depth 14 in >= 50% of roots, else the
     intervention does not reach the search.

Outcomes at depth 14 versus BASE. q = share of roots with another best move;
n = mean log2(nodes / BASE nodes). PLUS/MINUS and PERM1..3 are averaged within
root first.
  H1 content: d = q(REFRESH) - q(PLUS/MINUS). Interval above 0: SUPPORTED;
     upper end < .05: NOT_LARGER_THAN_MINIMAL; else INCONCLUSIVE.
  H2 assignment: d = q(REFRESH) - q(PERM). Interval excludes 0: SUPPORTED;
     inside (-.05, .05): EQUIVALENT; else INCONCLUSIVE.
  H3 cost: n(REFRESH). Interval excludes 0: SUPPORTED (sign reported); inside
     (-.05, .05): EQUIVALENT; else INCONCLUSIVE.
  H4 quality: on roots where REFRESH picks another move, the clean engine
     scores both moves with `go depth 20 searchmoves m` in fresh processes;
     c = cp(REFRESH move) - cp(BASE move), each side clipped to +-1000, bound
     or mate scores mapped to +-1000. Interval of the mean excludes 0:
     SUPPORTED (sign); inside (-5, 5) cp: EQUIVALENT; else INCONCLUSIVE.
     The referee shares SF16's own biases, including the freeze.
COMMON, RESIDUAL, score changes and strata by |BASE score| (< 100, 100-299,
>= 300 cp) are descriptive. No multiplicity correction: four separate claims.

Scope: SF16 at these settings. Not a strength (Elo) claim, and not evidence
about any NNUE feature: the intervention is a scalar at ply 1.
"""
import argparse
import hashlib
import json
import math
import os
import random
import statistics
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import capture_outer_native as C
from inspector import NETWORK, SOURCE, require

DEPTH, REFEREE = 14, 20
ARMS = ('BASE', 'ZERO', 'REFRESH', 'COMMON', 'RESIDUAL', 'PERM1', 'PERM2', 'PERM3', 'PLUS', 'MINUS', 'LEAK')
PERMS, BUMPS, LEAK_ROOTS = ('PERM1', 'PERM2', 'PERM3'), ('PLUS', 'MINUS'), 40

HEADER = r'''
namespace C3X {
void begin(Position& pos, const std::vector<Move>& moves, int depth);
void fresh(const Position& pos, Value v);
Value use(const Position& pos, Value v);
Value raw(int ply, Value v);
}
'''
BODY = r'''
#include <cstdio>
#include <random>
#include <string>
#include <unordered_map>
namespace Stockfish::C3X {
namespace {
struct Row { Key key; int now, delta, dose; };
std::unordered_map<Key, int> seen;
std::unordered_map<Key, Row> table;
int median = 0;
long reads, same, applied;
Value raw1 = VALUE_NONE, used1 = VALUE_NONE;
const std::string& arm() {
  static const std::string a = std::getenv("C3X_ARM") ? std::getenv("C3X_ARM") : "BASE";
  return a;
}
std::FILE* out() {
  static std::FILE* f = [] {
    const char* p = std::getenv("C3X_OUT");
    std::FILE* g = p ? std::fopen(p, "w") : nullptr;
    if (g) std::atexit([] {
      std::fprintf(out(), "{\"reads\":%ld,\"same\":%ld,\"applied\":%ld}\n", reads, same, applied);
      std::fclose(out());
    });
    return g;
  }();
  return f;
}
}
void begin(Position& pos, const std::vector<Move>& moves, int depth) {
  Thread* th = pos.this_thread();
  auto nodes = th->nodes.load();
  std::vector<Row> rows;
  for (Move m : moves) {
    StateInfo st;
    pos.do_move(m, st);
    auto it = seen.find(pos.key());
    if (!pos.checkers() && it != seen.end()) {
      int now = int(Eval::evaluate(pos));
      rows.push_back({pos.key(), now, now - it->second, 0});
    }
    pos.undo_move(m);
  }
  th->nodes = nodes;
  table.clear();
  if (rows.empty()) return;
  std::sort(rows.begin(), rows.end(), [](const Row& a, const Row& b) { return a.key < b.key; });
  std::vector<int> d;
  for (const Row& r : rows) d.push_back(r.delta);
  std::vector<int> sorted = d;
  std::sort(sorted.begin(), sorted.end());
  median = sorted[(sorted.size() - 1) / 2];
  if (arm().rfind("PERM", 0) == 0) {
    std::mt19937_64 rng(pos.key() ^ Key(arm()[4]));
    for (size_t i = d.size() - 1; i > 0; --i) std::swap(d[i], d[rng() % (i + 1)]);
  }
  for (size_t i = 0; i < rows.size(); ++i) { rows[i].dose = d[i]; table[rows[i].key] = rows[i]; }
  if (out())
    std::fprintf(out(), "{\"depth\":%d,\"opt\":%d,\"n\":%d,\"median\":%d,\"min\":%d,\"max\":%d}\n", depth,
      int(th->optimism[~pos.side_to_move()]), int(rows.size()), median, sorted.front(), sorted.back());
}
void fresh(const Position& pos, Value v) { seen[pos.key()] = int(v); raw1 = used1 = v; }
Value use(const Position& pos, Value v) {
  auto it = seen.find(pos.key());
  ++reads;
  same += it != seen.end() && it->second == int(v);
  seen[pos.key()] = int(v);
  raw1 = used1 = v;
  auto t = table.find(pos.key());
  if (t == table.end() || arm() == "BASE") return v;
  const Row& r = t->second;
  const std::string& a = arm();
  int x = a == "ZERO" ? int(v) + 0 : a == "REFRESH" ? r.now : a == "COMMON" ? int(v) + median
        : a == "RESIDUAL" ? r.now - median : a == "MINUS" ? int(v) - 1
        : a == "PLUS" || a == "LEAK" ? int(v) + 1 : int(v) + r.dose;
  ++applied;
  return used1 = std::clamp(Value(x), VALUE_TB_LOSS_IN_MAX_PLY + 1, VALUE_TB_WIN_IN_MAX_PLY - 1);
}
Value raw(int ply, Value v) { return ply != 1 || v == VALUE_NONE ? v : arm() == "LEAK" ? used1 : raw1; }
}
'''
RAW = 'C3X::raw(ss->ply, ss->staticEval));'
EDITS = {
    'evaluate.h': [('namespace Stockfish {\n\nclass Position;', 'namespace Stockfish {\n\nclass Position;\n' + HEADER),
                   ('#include <string>\n', '#include <string>\n#include <vector>\n')],
    'evaluate.cpp': [('#include "uci.h"\n', '#include "uci.h"\n#include "position.h"\n')],
    'search.cpp': [
        ('          optimism[~us] = -optimism[us];\n',
         '          optimism[~us] = -optimism[us];\n'
         '          { std::vector<Move> c3x; for (const RootMove& rm : rootMoves) c3x.push_back(rm.pv[0]);\n'
         '            C3X::begin(rootPos, c3x, rootDepth); }\n'),
        ('        // ttValue can be used as a better position evaluation (~7 Elo)\n',
         '        if (ss->ply == 1) ss->staticEval = eval = C3X::use(pos, eval);\n\n'
         '        // ttValue can be used as a better position evaluation (~7 Elo)\n'),
        ('        ss->staticEval = eval = evaluate(pos);\n        // Save',
         '        ss->staticEval = eval = evaluate(pos);\n        if (ss->ply == 1) C3X::fresh(pos, eval);\n        // Save'),
        ('            // ttValue can be used as a better position evaluation (~13 Elo)\n',
         '            if (ss->ply == 1) ss->staticEval = bestValue = C3X::use(pos, bestValue);\n\n'
         '            // ttValue can be used as a better position evaluation (~13 Elo)\n'),
        ('        // Stand pat. Return immediately', '        if (ss->ply == 1 && !ss->ttHit) C3X::fresh(pos, ss->staticEval);\n        // Stand pat. Return immediately'),
        ('BOUND_LOWER, depth - 3, move, ss->staticEval);', 'BOUND_LOWER, depth - 3, move, ' + RAW),
        ('                  depth, bestMove, ss->staticEval);', '                  depth, bestMove, ' + RAW),
        ('              ttDepth, bestMove, ss->staticEval);', '              ttDepth, bestMove, ' + RAW)],
}


def parse(lines):
    """Last unbounded info line of each depth -> {depth: [move, score, nodes]}."""
    out = {}
    for line in lines:
        w = line.split()
        if w[:2] == ['info', 'depth'] and 'pv' in w and 'lowerbound' not in w and 'upperbound' not in w:
            s = w.index('score')
            out[int(w[2])] = [w[w.index('pv') + 1], w[s + 1:s + 3], int(w[w.index('nodes') + 1])]
    return out


def go(exe, fen, arm=None, depth=DEPTH, move=None, log=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith('C3X_')}
    if arm:
        env.update(C3X_ARM=arm, C3X_OUT=str(log))
    p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
    p.stdin.write('setoption name Hash value 16\nsetoption name Threads value 1\nucinewgame\n'
                  f'position fen {fen}\ngo depth {depth}' + (f' searchmoves {move}' if move else '') + '\n')
    p.stdin.flush()
    lines = []
    for line in p.stdout:
        lines.append(line)
        if line.startswith('bestmove'):
            break
    p.stdin.write('quit\n'); p.stdin.flush(); p.wait()
    rows = [json.loads(x) for x in Path(log).read_text().splitlines()] if arm and Path(log).exists() else []
    return {'best': lines[-1].split()[1], 'depths': parse(lines), 'table': [r for r in rows if 'depth' in r],
            'counts': next((r for r in rows if 'reads' in r), None)}


def cp(score):
    kind, v = score[0], int(score[1])
    return max(-1000, min(1000, v)) if kind == 'cp' else (1000 if v > 0 else -1000)


def interval(values, families, draws=10000):
    """Mean and percentile interval; families are the resampled unit."""
    groups = {}
    for v, f in zip(values, families):
        s = groups.setdefault(f, [0.0, 0])
        s[0] += v; s[1] += 1
    g = [groups[k] for k in sorted(groups)]
    rng = random.Random(0)
    means = []
    for _ in range(draws):
        pick = rng.choices(g, k=len(g))
        means.append(sum(s for s, _ in pick) / sum(n for _, n in pick))
    means.sort()
    return {'mean': sum(values) / len(values), 'low': means[int(.025 * draws)], 'high': means[int(.975 * draws) - 1],
            'roots': len(values), 'families': len(g)}


def two_sided(ci, margin):
    ci['status'] = ('SUPPORTED' if ci['low'] > 0 or ci['high'] < 0 else
                    'EQUIVALENT' if -margin < ci['low'] and ci['high'] < margin else 'INCONCLUSIVE')
    return ci


def one_sided(ci, margin):
    ci['status'] = 'SUPPORTED' if ci['low'] > 0 else 'NOT_LARGER_THAN_MINIMAL' if ci['high'] < margin else 'INCONCLUSIVE'
    return ci


def share(run):
    c = run['counts']
    return c['same'], c['reads']


def gates(roots):
    kept = [r for r in roots if not r['excluded']]
    g2 = sum(r['CLEAN']['depths'] != r['BASE']['depths'] or r['BASE']['depths'] != r['ZERO']['depths']
             or len({r[a]['best'] for a in ('CLEAN', 'BASE', 'ZERO')}) > 1 for r in kept)
    tt = {}
    for arm in ARMS:
        pairs = [share(r[arm]) for r in kept if arm in r]
        reads = sum(n for _, n in pairs)
        tt[arm] = sum(s for s, _ in pairs) / reads if reads else 0
    reach = sum(r['PLUS']['depths'][DEPTH][2] != r['BASE']['depths'][DEPTH][2] for r in kept) / len(kept)
    zero_applied = sum(r['ZERO']['counts']['applied'] for r in kept)
    return {'G2': {'mismatched_roots': g2, 'zero_writes': zero_applied, 'pass': g2 == 0 and zero_applied > 0},
            'G3': {'raw_share': tt, 'pass': all(v >= .99 for a, v in tt.items() if a != 'LEAK') and tt['LEAK'] < .99},
            'G4': {'plus_changes_nodes': reach, 'pass': reach >= .5}}


def analyze(roots):
    kept = [r for r in roots if not r['excluded']]
    fam = [r['family'] for r in kept]
    last = lambda r, a: r[a]['depths'][DEPTH]
    moved = {a: [float(r[a]['best'] != r['BASE']['best']) for r in kept] for a in ARMS if a not in ('LEAK', 'BASE', 'ZERO')}
    cost = {a: [math.log2(last(r, a)[2] / last(r, 'BASE')[2]) for r in kept] for a in moved}
    score = {a: [abs(cp(last(r, a)[1]) - cp(last(r, 'BASE')[1])) for r in kept] for a in moved}
    mean = lambda d, names: [sum(x) / len(names) for x in zip(*(d[n] for n in names))]
    minus = lambda x, y: [a - b for a, b in zip(x, y)]
    out = {'H1': one_sided(interval(minus(moved['REFRESH'], mean(moved, BUMPS)), fam), .05),
           'H2': two_sided(interval(minus(moved['REFRESH'], mean(moved, PERMS)), fam), .05),
           'H3': two_sided(interval(cost['REFRESH'], fam), .05)}
    ref = [(cp(r['referee'][0]) - cp(r['referee'][1]), r['family']) for r in kept if r.get('referee')]
    out['H4'] = two_sided(interval([v for v, _ in ref], [f for _, f in ref]), 5) if ref else {'status': 'HOLD', 'roots': 0}
    strata = {}
    for name, lo, hi in (('<100', 0, 100), ('100-299', 100, 300), ('>=300', 300, 10**9)):
        idx = [i for i, r in enumerate(kept) if lo <= abs(cp(last(r, 'BASE')[1])) < hi]
        strata[name] = {'roots': len(idx), 'moved': {a: sum(v[i] for i in idx) / len(idx) for a, v in moved.items()} if idx else None}
    final = [r['REFRESH']['table'][-1] for r in kept if r['REFRESH']['table']]
    return {'verdicts': out, 'moved': {a: interval(v, fam) for a, v in moved.items()}, 'log2_nodes': {a: interval(v, fam) for a, v in cost.items()},
            'abs_score_change_median': {a: statistics.median(v) for a, v in score.items()},
            'abs_score_change_mean': {a: statistics.mean(v) for a, v in score.items()}, 'strata': strata,
            'dose_last_iteration': {'median_abs_common': statistics.median(abs(t['median']) for t in final),
                                    'median_range': statistics.median(t['max'] - t['min'] for t in final)} if final else None}


def cohort(folder):
    from nnue_transformer import cohort as archive
    return [{'case': r['case'], 'family': r['family'], 'archive': k, 'fen': root.fen()}
            for k in 'bc' for r, root, _ in archive(Path(folder) / f'c3x-r82{k}-native.zip', k)]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('source', type=Path); p.add_argument('net', type=Path); p.add_argument('archives', type=Path)
    p.add_argument('--output', type=Path, required=True); p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--limit', type=int, help='timing smoke only; output is marked NOT_A_RESULT')
    a = p.parse_args()
    roots = cohort(a.archives)
    require(len(roots) == 576, 'COHORT')
    roots = roots[:a.limit]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / 'x').mkdir(); (work / 'clean').mkdir()
        exe = C.build(a.source, a.net, work / 'x', EDITS, BODY)
        clean = C.build(a.source, a.net, work / 'clean', {}, '')

        def one(i):
            r = roots[i]
            r['CLEAN'] = go(clean, r['fen'])
            for arm in ARMS:
                if arm != 'LEAK' or i < LEAK_ROOTS:
                    r[arm] = go(exe, r['fen'], arm, log=work / f'{i}-{arm}')
            r['excluded'] = any(DEPTH not in r[k]['depths'] for k in ('CLEAN',) + ARMS if k in r)
            if not r['excluded'] and r['REFRESH']['best'] != r['BASE']['best']:
                pair = [go(clean, r['fen'], depth=REFEREE, move=r[k]['best'])['depths'] for k in ('REFRESH', 'BASE')]
                r['referee'] = [d[max(d)][1] for d in pair]
                r['referee_depth'] = [max(d) for d in pair]
        with ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(one, range(len(roots))))
        shas = [hashlib.sha256(x.read_bytes()).hexdigest() for x in (exe, clean)]
    g = gates(roots)
    result = {'schema': 'c3x-freeze-intervention-v1', 'source': SOURCE, 'network': NETWORK, 'engine_sha256': shas, 'depth': DEPTH,
              'roots': len(roots), 'excluded': [r['case'] for r in roots if r['excluded']], 'G1': C.BENCH, 'gates': g}
    held = a.limit is not None or not all(x['pass'] for x in g.values())
    result['status'] = 'NOT_A_RESULT' if a.limit is not None else 'HOLD' if held else 'GATES_PASS'
    if a.limit is None:
        result['analysis'] = analyze(roots)
        if held:
            for v in result['analysis']['verdicts'].values():
                v['status'] = 'HOLD'
    result['per_root'] = roots
    with a.output.open('x', encoding='utf-8') as f:
        json.dump(result, f, sort_keys=True); f.write('\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'per_root'}, indent=1))


if __name__ == '__main__':
    main()
