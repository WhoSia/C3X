"""Aligned finite-prefix comparisons, never extrapolated past observed lines."""
from concept_history import replay


def summarize(report, horizon):
    events = report['events'][:horizon]
    counts = {'B': 0, 'b': 0}
    trajectories = {p: [0] for p in counts}
    for e in events:
        for p in counts:
            counts[p] += e['transition']['bishop_target_delta'][p]
            trajectories[p].append(counts[p])
    return {p: {'trajectory': values, 'net': values[-1], 'peak': max(values),
                'trough': min(values), 'exposure': sum(values[1:]),
                'first_gain_ply': next((i for i, v in enumerate(values) if v > 0), None)}
            for p, values in trajectories.items()}


def compare_paths(fen, first, second, *, max_plies=256):
    a = replay(fen, first, max_plies=max_plies)
    b = replay(fen, second, max_plies=max_plies)
    lengths = [len(r['events']) for r in (a,b)]
    horizon = min(lengths)
    return {'schema':'c3x-concept-plan-v1','observed_plies':lengths,
            'common_plies':horizon,'unequal_length':lengths[0]!=lengths[1],
            'aligned':[summarize(r,horizon) for r in (a,b)],
            'full_reports':[a,b],
            'scope':'observed prefixes only; exposure is ply-summed relative geometric target count, not evaluation or forced plan'}


def compare_archived_row(row):
    """Root candidates plus observed child PVs, not a new engine search."""
    pair = row['pair']
    obs = row['search']['observed']
    if len(pair)!=2 or len(set(pair))!=2 or len(obs)!=2:
        raise ValueError('PLAN_PAIR')
    pv = [r.get('pv_uci') for r in obs]
    if any(x is None for x in pv):
        return {'case':row['case'],'status':'MISSING_PV'}
    if any(not isinstance(x,list) for x in pv):
        raise ValueError('PLAN_PV')
    return {'case':row['case'],'family':row['family'],'split':row['split'],
            'status':'OBSERVED_PREFIX','plan':compare_paths(row['fen'],[pair[0],*pv[0]],[pair[1],*pv[1]])}


def run(contrast):
    from kernel_controls import receipt
    rows = receipt(contrast, 'contrast')
    return {'schema':'c3x-archived-concept-plans-v1',
            'scope':'locked contrast receipt; observed PV prefixes only',
            'rows':[compare_archived_row(rows[k]) for k in sorted(rows)]}


if __name__ == '__main__':
    import argparse
    import json
    from pathlib import Path
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('contrast')
    p.add_argument('--output', required=True)
    args = p.parse_args()
    result = run(args.contrast)
    with Path(args.output).open('x', encoding='utf-8') as f:
        json.dump(result, f, sort_keys=True, allow_nan=False)
        f.write('\n')
