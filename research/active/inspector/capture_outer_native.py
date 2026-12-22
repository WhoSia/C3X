"""Capture outer-eval receipts (v2) at their point of use in a real SF16 search.

Preregistered 2026-12-23 (Claude) before first execution.

Instrumentation: a temporary copy of pinned SF16 (68e1e9b3) records every
non-check static eval at the site that consumes it, tagged
FRESH | TT | NULL_NEGATION | EXCLUDED_REUSE. A shadow map per position key
keeps each computed eval with its optimism, rule50, root depth and ply, so a
TT eval that differs from evaluate() now is traced to the row that made it.
Admission gate: instrumented `bench` must equal 2,593,605 nodes, else HOLD.

Data (frozen): the standard-chess positions of SF16 `bench` that have legal
moves (Chess960 entries excluded), one process each, Threads 1, Hash 16,
MultiPV 1, `go depth 14`. The unit is the root position; nodes are not
independent samples. Exposed positions: engine mechanism, not chess skill.

E1 parity. For each distinct FRESH root-child row in NNUE mode, rebuild psqt
   and positional from FEN + pinned network, non-pawn material from the FEN,
   and the final value with nnue_outer_eval (psq and optimism stay native).
   PASS iff 0 mismatches, every index mutant M1..M4 breaks >=1 row, and
   treating TT rows as FRESH breaks >=1 row.
E2 availability. f = share of root children whose first static eval at root
   depth 14 is FRESH. Median over roots <=.05: SUPPORTED ("no fresh child
   evals at target depth"); >=.50 REFUTED; else INCONCLUSIVE.
E3 origin. g = share of root children consuming a TT eval at root depth 14
   whose source row was computed at root depth 1, ply 1. Median over roots
   >=.80 SUPPORTED ("sibling evals are frozen at iteration 1"); <=.50
   REFUTED; else INCONCLUSIVE.
E4 cause (descriptive, all plies). Split TT evals that differ from evaluate()
   now into OPTIMISM, RULE50, BOTH, NULL_INHERITED, UNMATCHED. Matching is by
   value to the latest equal row; keys whose equal rows include both a
   computed and a null-negated value are counted as ambiguous.
E5 receipts. Per root, pair the final best move with the sibling of lowest
   child value at root depth 1; report explain() status counts.

E6 width (added and preregistered 2026-12-23 after E1-E5 at MultiPV 1, before
   any MultiPV 3 run). The 2026-12-17 Claude audit showed that evaluate(),
   recomputed per PV line, gives siblings different values within one depth.
   That is not what the search reads. With --multipv 3, c = share of root
   children seen on >=2 PV lines at root depth 14 whose first consumed static
   eval per line is identical. Median over roots >=.95: SUPPORTED ("consumed
   sibling evals do not depend on the PV line"); <=.50 REFUTED; else
   INCONCLUSIVE. The same share for the recomputed value is the contrast and
   must be lower, else the check does not discriminate -> HOLD. E2-E5 are
   descriptive only at this width.

Scope: what static value the search read, not why a move was chosen.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from unittest import mock

import nnue_transformer as T
from inspector import NETWORK, SOURCE, require
from nnue_eval_explainer import explain
from nnue_outer_eval import evaluate
from nnue_stacks import forward
from harness.c3x_rule_oracle import Board

BENCH = 2593605
DEPTH = 14
TAGS = ('FRESH', 'TT', 'NULL_NEGATION', 'EXCLUDED_REUSE')
CAUSES = ('SAME', 'OPTIMISM', 'RULE50', 'BOTH', 'NULL_INHERITED', 'UNMATCHED', 'AMBIGUOUS')

HEADER = r'''
namespace C3X {
struct Operands { int psqt, positional, psq, npm, opt, r50, classical; };
extern Operands last;
void observe(const Position& pos, int ply, Move prev, int depth, int pvIdx, int tag, Value used);
}
'''
BODY = r'''
#include <cstdio>
#include <unordered_map>
namespace Stockfish::C3X {
Operands last;
namespace {
struct Row { int tag, opt, r50, depth, ply, value; };
std::unordered_map<Key, std::vector<Row>> shadow;
long uses[4], causes[7];
std::FILE* out() {
  static std::FILE* f = [] {
    const char* p = std::getenv("C3X_OUT");
    std::FILE* g = p ? std::fopen(p, "w") : nullptr;
    if (g) std::atexit([] {
      std::fprintf(out(), "{\"totals\":{\"uses\":[%ld,%ld,%ld,%ld],\"causes\":[%ld,%ld,%ld,%ld,%ld,%ld,%ld]}}\n",
        uses[0], uses[1], uses[2], uses[3], causes[0], causes[1], causes[2], causes[3], causes[4], causes[5], causes[6]);
      std::fclose(out());
    });
    return g;
  }();
  return f;
}
}
void observe(const Position& pos, int ply, Move prev, int depth, int pvIdx, int tag, Value used) {
  if (!out()) { if (tag) Eval::evaluate(pos); return; }   // bench: same extra work, no log
  ++uses[tag];
  int opt = pos.this_thread()->optimism[pos.side_to_move()], r50 = pos.rule50_count();
  Row src{tag, opt, r50, depth, ply, int(used)};
  int now = tag ? int(Eval::evaluate(pos)) : int(used);
  auto& rows = shadow[pos.key()];
  if (tag == 1) {
    const Row* hit = nullptr; bool computed = false, negated = false;
    for (const Row& r : rows) if (r.value == int(used)) { hit = &r; (r.tag == 2 ? negated : computed) = true; }
    if (computed && negated) ++causes[6];
    int c = int(used) == now ? 0 : !hit ? 5 : hit->tag == 2 ? 4
          : hit->opt != opt ? (hit->r50 != r50 ? 3 : 1) : hit->r50 != r50 ? 2 : 5;
    ++causes[c];
    if (hit) src = *hit; else src.tag = -1;
  }
  else if (tag == 0 || tag == 2) rows.push_back(src);
  if (ply == 1)
    std::fprintf(out(), "{\"fen\":\"%s\",\"move\":\"%s\",\"depth\":%d,\"pv_idx\":%d,\"tag\":%d,\"used\":%d,\"now\":%d,"
      "\"op\":[%d,%d,%d,%d,%d,%d,%d],\"src\":[%d,%d,%d,%d,%d]}\n",
      pos.fen().c_str(), UCI::move(prev, false).c_str(), depth, pvIdx, tag, int(used), now,
      last.psqt, last.positional, last.psq, last.npm, last.opt, last.r50, last.classical,
      src.tag, src.opt, src.r50, src.depth, src.ply);
}
}
'''
OBS = 'C3X::observe(pos, ss->ply, (ss-1)->currentMove, thisThread->rootDepth, int(thisThread->pvIdx), c3xTag, ss->staticEval);\n'
EDITS = {
    'evaluate.h': [('namespace Stockfish {\n\nclass Position;', 'namespace Stockfish {\n\nclass Position;\n' + HEADER)],
    'nnue/evaluate_nnue.cpp': [
        ('    if (complexity)\n', '    C3X::last.psqt = int(psqt); C3X::last.positional = int(positional);\n    if (complexity)\n')],
    'evaluate.cpp': [
        ('  // Damp down the evaluation linearly when shuffling\n',
         '  C3X::last.psq = int(psq); C3X::last.npm = int(pos.non_pawn_material());\n'
         '  C3X::last.opt = int(pos.this_thread()->optimism[pos.side_to_move()]);\n'
         '  C3X::last.r50 = pos.rule50_count(); C3X::last.classical = useClassical;\n'
         '  // Damp down the evaluation linearly when shuffling\n')],
    'search.cpp': [
        ('    // Step 6. Static evaluation of the position\n', '    int c3xTag;\n    // Step 6. Static evaluation of the position\n'),
        ('        eval = ss->staticEval;\n    }\n', '        eval = ss->staticEval; c3xTag = 3;\n    }\n'),
        ('        ss->staticEval = eval = tte->eval();\n', '        c3xTag = 1; ss->staticEval = eval = tte->eval();\n'),
        ('            ss->staticEval = eval = evaluate(pos);\n', '            ss->staticEval = eval = (c3xTag = 0, evaluate(pos));\n'),
        ('        ss->staticEval = eval = evaluate(pos);\n        // Save', '        ss->staticEval = eval = evaluate(pos); c3xTag = 0;\n        // Save'),
        ('    // Use static evaluation difference to improve', '    ' + OBS + '    // Use static evaluation difference to improve'),
        ('        bestValue = futilityBase = -VALUE_INFINITE;\n    else\n    {\n',
         '        bestValue = futilityBase = -VALUE_INFINITE;\n    else\n    {\n        int c3xTag = 1;\n'),
        ('                ss->staticEval = bestValue = evaluate(pos);\n', '                ss->staticEval = bestValue = (c3xTag = 0, evaluate(pos));\n'),
        ('            ss->staticEval = bestValue = (ss-1)->currentMove != MOVE_NULL ? evaluate(pos)\n',
         '            c3xTag = (ss-1)->currentMove != MOVE_NULL ? 0 : 2,\n            ss->staticEval = bestValue = (ss-1)->currentMove != MOVE_NULL ? evaluate(pos)\n'),
        ('        // Stand pat. Return immediately', '        ' + OBS + '        // Stand pat. Return immediately')],
}


def build(src, net, work, all_edits=None, body=None):
    """Instrument a copy of the pinned source; exact single-match edits only."""
    head = subprocess.run(['git', '-C', str(src), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(['git', '-C', str(src), 'status', '--porcelain', '-uno'], capture_output=True, text=True).stdout
    require(head == SOURCE and not dirty, 'SF16_SOURCE')
    raw = Path(net).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, 'NETWORK_SHA')
    names = subprocess.run(['git', '-C', str(src), 'ls-files', 'src'], capture_output=True, text=True, check=True).stdout.split()
    for n in names:
        (work / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(src) / n, work / n)
    d = work / 'src'
    (d / 'nn-5af11540bbfe.nnue').write_bytes(raw)
    for name, edits in (EDITS if all_edits is None else all_edits).items():
        text = (d / name).read_text()
        for old, new in edits:
            require(text.count(old) == 1, f'EDIT_ANCHOR {name}: {old.strip()[:50]}')
            text = text.replace(old, new)
        if name == 'evaluate.cpp':
            text += BODY if body is None else body
        (d / name).write_text(text)
    r = subprocess.run(['make', '-j2', 'build', 'ARCH=x86-64-avx2', 'COMP=gcc'], cwd=d, capture_output=True, text=True)
    require(r.returncode == 0, 'BUILD ' + r.stderr[-1500:])
    exe = d / 'stockfish'
    bench = subprocess.run([str(exe), 'bench'], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != 'C3X_OUT'})
    nodes = int(re.search(r'Nodes searched\s*:\s*(\d+)', bench.stderr).group(1))
    require(nodes == BENCH, f'BENCH {nodes}')
    return exe


def positions(src):
    text = (Path(src) / 'src/benchmark.cpp').read_text()
    text = text[text.index('Defaults = {'):text.index('// Chess 960')]
    return [s for s in re.findall(r'^\s*"([^"]+)"', text, re.M) if not s.startswith('setoption')]


def search(exe, position, log, multipv=1):
    fen, _, moves = position.partition(' moves ')
    p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**os.environ, 'C3X_OUT': str(log)})
    p.stdin.write('setoption name Hash value 16\nsetoption name Threads value 1\n'
                  f'setoption name MultiPV value {multipv}\nucinewgame\n'
                  f'position fen {fen}' + (f' moves {moves}' if moves else '') + f'\ngo depth {DEPTH}\n')
    p.stdin.flush()
    for line in p.stdout:
        if line.startswith('bestmove'):
            best = line.split()[1]
            break
    p.stdin.write('quit\n'); p.stdin.flush(); p.wait()
    rows = [json.loads(x) for x in Path(log).read_text().splitlines()] if Path(log).exists() else []
    totals = next((r['totals'] for r in rows if 'totals' in r), None)
    return best, [r for r in rows if 'fen' in r], totals


def material(board):
    v = {'n': 781, 'b': 825, 'r': 1276, 'q': 2538}
    return sum(v.get(p.lower(), 0) for p in board.b)


def rebuilt(row, params):
    """Return whether FEN + network reproduce native operands and the used value."""
    b = Board.parse(row['fen'])
    _, bias, w, p, stacks = params
    t = T.transform(b, bias, w, p)
    pos = forward(stacks[t['bucket']], t['transform'])['scalar'][2]
    psqt, positional, psq, npm, opt, r50, _ = row['op']
    r = evaluate(use_nnue=True, psq=psq, non_pawn_material=material(b), optimism=opt, rule50=b.half, psqt=t['psqt'], positional=pos)
    return (t['psqt'], pos, material(b), b.half) == (psqt, positional, npm, r50) and r['final_internal_value'] == row['used']


def candidate(row):
    psqt, positional, psq, npm, opt, r50, _ = row['op']
    return {'move_uci': row['move'], 'side_to_move': 'white' if row['fen'].split()[1] == 'w' else 'black',
            'inputs': dict(psqt=psqt, positional=positional, psq=psq, non_pawn_material=npm, optimism=opt, rule50=r50),
            'capture': {'eval_source': TAGS[row['tag']], 'pv_idx': row['pv_idx'], 'root_depth': row['depth'], 'rule50': r50},
            'observed_final_internal_value': row['used']}


def firsts(rows, depth):
    out = {}
    for r in rows:
        if r['depth'] == depth:
            out.setdefault(r['move'], r)
    return out


def verdict(values, high, low, high_label, low_label):
    if not values:
        return {'status': 'HOLD', 'roots': 0}
    m = statistics.median(values)
    return {'median': m, 'roots': len(values), 'status': high_label if m >= high else low_label if m <= low else 'INCONCLUSIVE'}


def width(runs):
    """E6: per root, share of children with one value across PV lines."""
    used, now = [], []
    for _, _, rows, _ in runs:
        lines = {}
        for r in rows:
            if r['depth'] == DEPTH:
                lines.setdefault(r['move'], {}).setdefault(r['pv_idx'], (r['used'], r['now']))
        seen = [list(v.values()) for v in lines.values() if len(v) >= 2]
        if seen:
            for i, dest in enumerate((used, now)):
                dest.append(sum(len({x[i] for x in v}) == 1 for v in seen) / len(seen))
    out = verdict(used, .95, .5, 'SUPPORTED', 'REFUTED')
    if used:
        out['recomputed_median'] = statistics.median(now)
        if out['recomputed_median'] >= out['median']:
            out['status'] = 'HOLD'
    return out


def analyze(runs, params, sha):
    from test_nnue_index_cpp import mutant
    fresh, stale = {}, []
    for r in (x for _, _, rows, _ in runs for x in rows):
        if r['op'][6]:
            continue
        if r['tag'] == 0:
            fresh[(r['fen'], r['used'], tuple(r['op']))] = r
        elif r['tag'] == 1:
            stale.append(r)
    fresh = list(fresh.values())
    bad = sum(not rebuilt(r, params) for r in fresh)
    broken = {}
    for k in ('M1', 'M2', 'M3', 'M4'):
        with mock.patch.object(T, 'indices', mutant(k)):
            broken[k] = sum(not rebuilt(r, params) for r in fresh)
    as_fresh = sum(r['used'] != r['now'] for r in stale)
    e1 = {'fresh_rows': len(fresh), 'mismatches': bad, 'mutants_broken': broken, 'tt_rows': len(stale), 'tt_rows_not_equal_now': as_fresh,
          'status': 'PASS' if fresh and not bad and all(broken.values()) and as_fresh else 'FAIL'}
    f, g, per_root, receipts, reports = [], [], [], [], Counter()
    for pos, best, rows, totals in runs:
        last, first = firsts(rows, DEPTH), firsts(rows, 1)
        row = {'position': pos, 'bestmove': best, 'children_at_target': len(last), 'children_at_1': len(first), 'totals': totals}
        if last:
            row['fresh_share'] = sum(r['tag'] == 0 for r in last.values()) / len(last)
            f.append(row['fresh_share'])
            tt = [r for r in last.values() if r['tag'] == 1]
            if tt:
                row['iteration1_share'] = sum(r['src'][3:] == [1, 1] for r in tt) / len(tt)
                row['source_optimisms'] = sorted({r['src'][1] for r in tt if r['src'][0] == 0})
                row['changed_share'] = sum(r['used'] != r['now'] for r in tt) / len(tt)
                g.append(row['iteration1_share'])
        others = [r for m, r in first.items() if m != best]
        if best in first and others:
            pair = [first[best], min(others, key=lambda r: (r['used'], r['move']))]
            receipt = {'schema': 'c3x-sf16-outer-pair-v2', 'source_commit': SOURCE, 'network_sha256': NETWORK, 'engine_sha256': sha,
                       'side_to_move': candidate(pair[0])['side_to_move'], 'candidates': [candidate(r) for r in pair]}
            x = explain(receipt)
            reports[x['status'] + (':' + x['reason'] if 'reason' in x else '')] += 1
            receipts.append({'position': pos, 'receipt': receipt, 'status': x['status']})
        else:
            reports['NO_PAIR'] += 1
        per_root.append(row)
    sums = {k: [sum(c) for c in zip(*(t[k] for _, _, _, t in runs if t))] for k in ('uses', 'causes')}
    return {'schema': 'c3x-outer-capture-v1', 'source': SOURCE, 'network': NETWORK, 'engine_sha256': sha, 'depth': DEPTH, 'roots': len(runs),
            'E1': e1, 'E2': verdict(f, .5, .05, 'REFUTED', 'SUPPORTED'), 'E3': verdict(g, .8, .5, 'SUPPORTED', 'REFUTED'),
            'E4': {'uses': dict(zip(TAGS, sums['uses'])), 'tt_causes': dict(zip(CAUSES, sums['causes']))},
            'E5': dict(reports), 'per_root': per_root, 'receipts': receipts}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('source', type=Path); p.add_argument('net', type=Path); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--multipv', type=int, choices=(1, 3), default=1)
    a = p.parse_args()
    params = T.parameters(a.net.read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        exe = build(a.source, a.net, work)
        sha = hashlib.sha256(exe.read_bytes()).hexdigest()
        runs = []
        for i, pos in enumerate(positions(a.source)):
            best, rows, totals = search(exe, pos, work / f'{i}.jsonl', a.multipv)
            if best != '(none)':
                runs.append((pos, best, rows, totals))
        result = analyze(runs, params, sha)
        result.update(multipv=a.multipv, E6=width(runs) if a.multipv > 1 else None)
    with a.output.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=1, sort_keys=True); f.write('\n')
    print(json.dumps({k: result[k] for k in ('roots', 'E1', 'E2', 'E3', 'E4', 'E5', 'E6')}, indent=1))


if __name__ == '__main__':
    main()
