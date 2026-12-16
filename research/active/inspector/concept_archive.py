"""Join existing locked contrast evidence to concept transitions and NNUE traces.

Run from the repository root with PYTHONPATH=research/active/inspector:.
This is a diagnostic dataset builder, not a trained probe or an intervention.
"""
import argparse
import json
from pathlib import Path
from collections import Counter
from concept_transition import transition
from harness.c3x_rule_oracle import Board, legal, push, parse_move, uci


def require(ok, label):
    if not ok:
        raise ValueError(label)


def join_case(row, record):
    pair = row['pair']
    require(len(pair) == 2 and len(set(pair)) == 2 and
            row['case'] == record['case'] and row['family'] == record['family'] and
            row['split'] == record['split'] and pair == record['pair'] ==
            [c['uci'] for c in record['children']] == [f['uci'] for f in row['facts']], 'CONCEPT_JOIN')
    root = Board.parse(row['fen'])
    require(bool(root.turn == 1) == record['mover_white'], 'CONCEPT_POV')
    allowed = set(legal(root))
    moves = list(map(parse_move, pair))
    require(set(moves) <= allowed, 'CONCEPT_LEGAL')
    children = [push(root, m) for m in moves]
    for b, f in zip(children, row['facts']):
        replies = sorted(map(uci, legal(b)))
        require(replies == sorted(f['replies']) and len(replies) == f['reply_count'], 'CONCEPT_REPLY_REPLAY')
    result = {k: row[k] for k in ('case', 'family', 'split', 'fen', 'pair')}
    result['transitions'] = [transition(root.b, b.b) for b in children]
    a, b = [c['activation'] for c in record['children']]
    result['neural_status'] = 'MISSING' if a is None or b is None else 'CROSS_BUCKET'
    if a is not None and b is not None:
        for x in (a, b):
            require(len(x['meta']) == 3 and type(x['meta'][0]) is int and
                    0 <= x['meta'][0] < 8 and x['meta'][2] == int(root.turn == 1), 'CONCEPT_META')
        if a['meta'][0] == b['meta'][0]:
            result['neural_status'] = 'SAME_BUCKET'
            result['bucket'] = a['meta'][0]
            for key, width in (('transform', 1536), ('ac1', 32)):
                require(all(len(x[key]) == width and all(type(v) is int and 0 <= v <= 127
                            for v in x[key]) for x in (a,b)), 'CONCEPT_VECTOR')
                result[key+'_delta'] = [i-j for i,j in zip(a[key],b[key])]
    return result


def join_all(locked, records):
    seen, output = set(), []
    for r in records:
        case = r['case']
        require(case not in seen and case in locked, 'CONCEPT_CASE_COVERAGE')
        output.append(join_case(locked[case], r))
        seen.add(case)
    require(seen == set(locked), 'CONCEPT_CASE_COVERAGE')
    return {'schema': 'c3x-concept-transition-archive-v1', 'rows': output,
            'counts': dict(Counter(r['neural_status'] for r in output)),
            'scope': 'exposed archives; geometry and observed activations, not learned mechanisms'}


def run(native_b, native_c, contrast):
    from inspector import load
    from kernel_controls import receipt
    locked = receipt(contrast, 'contrast')
    records = [r for path, kind in ((native_b, 'b'), (native_c, 'c'))
               for r in load(path, kind)[0]['records']]
    return join_all(locked, records)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('native_b', 'native_c', 'contrast'):
        p.add_argument(key)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    result = run(args.native_b, args.native_c, args.contrast)
    with Path(args.output).open('x', encoding='utf-8') as f:
        json.dump(result, f, sort_keys=True, allow_nan=False)
        f.write('\n')
