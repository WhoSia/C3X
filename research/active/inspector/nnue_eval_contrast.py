"""Exact allocation of a fixed SF16 NNUE outer-evaluation contrast.

Input records must share the evaluator and score perspective. Hybrid inputs
need not describe reachable positions; allocations are arithmetic, not causal.
"""
from math import factorial
from nnue_outer_eval import evaluate

FIELDS = ('psqt', 'positional', 'psq', 'non_pawn_material', 'optimism', 'rule50')
STAGES = ('unadjusted_nnue', 'adjusted_nnue', 'before_rule50',
          'after_rule50', 'final_internal_value')


def contrast(a, b, *, perspective):
    if perspective not in ('white', 'black'):
        raise ValueError('OUTER_PERSPECTIVE')
    if any(set(x) != set(FIELDS) for x in (a,b)):
        raise ValueError('OUTER_FIELDS')
    endpoints = [evaluate(use_nnue=True, **x) for x in (a,b)]
    if any(r['status'] != 'RECONSTRUCTED_ARITHMETIC' or r['mode'] != 'NNUE' for r in endpoints):
        return {'status':'HOLD','reason':'NNUE_ENDPOINT_REQUIRED'}
    active = [k for k in FIELDS if a[k] != b[k]]
    n = len(active)
    denominator = factorial(n)
    values = []
    for mask in range(1 << n):
        x = dict(b)
        x.update({k:a[k] for i,k in enumerate(active) if mask & (1 << i)})
        try:
            r = evaluate(use_nnue=True, **x)
        except ValueError:
            return {'status':'HOLD','reason':'HYBRID_ARITHMETIC_OUT_OF_SCOPE'}
        if r['status'] != 'RECONSTRUCTED_ARITHMETIC' or r['mode'] != 'NNUE':
            return {'status':'HOLD','reason':'HYBRID_BRANCH_OUT_OF_SCOPE'}
        values.append(r['final_internal_value'])
    gap = endpoints[0]['final_internal_value']-endpoints[1]['final_internal_value']
    if values[-1]-values[0] != gap:
        raise ValueError('OUTER_ENDPOINT_PARITY')
    groups = {k:{'numerator':0,'min':0,'max':0} for k in FIELDS}
    for i,k in enumerate(active):
        marginal = [(mask.bit_count(),values[mask | (1<<i)]-v)
                    for mask,v in enumerate(values) if not mask & (1<<i)]
        groups[k] = {'numerator':sum(factorial(s)*factorial(n-s-1)*d for s,d in marginal),
                     'min':min(d for _,d in marginal),'max':max(d for _,d in marginal)}
    stage_gaps = [endpoints[0][k]-endpoints[1][k] for k in STAGES]
    increments = [stage_gaps[0]]+[v-u for u,v in zip(stage_gaps,stage_gaps[1:])]
    if sum(g['numerator'] for g in groups.values()) != denominator*gap or sum(increments) != gap:
        raise ValueError('OUTER_ALLOCATION_PARITY')
    return {'schema':'c3x-outer-contrast-v1','status':'RECONSTRUCTED_ARITHMETIC',
            'perspective':perspective,'inputs':[dict(a),dict(b)],'endpoints':endpoints,
            'gap':gap,'coalitions':len(values),'denominator':denominator,'groups':groups,
            'waterfall':[{'stage':k,'gap':g,'increment':d} for k,g,d in zip(STAGES,stage_gaps,increments)],
            'scope':'provided SF16 inputs; hybrid arithmetic allocation, not cp or causal search explanation'}
