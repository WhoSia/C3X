"""Sixteen-cell castling-rights contrasts and bounded Korean interpretation."""
FLAGS = 'KQkq'


def rights(mask):
    return ''.join(c for i,c in enumerate(FLAGS) if mask & (1 << i))


def mobius(values):
    if len(values) != 16 or any(type(v) is not int for v in values):
        raise ValueError('COMPLETE_INTEGER_TABLE')
    v = list(values)
    for i in range(4):
        for m in range(16):
            if m & (1 << i):
                v[m] -= v[m ^ (1 << i)]
    return v


def effects(values):
    terms = mobius(values)
    main = [sum(values[m | (1 << i)]-values[m] for m in range(16) if not m & (1 << i)) for i in range(4)]
    return dict(baseline=terms[0], anchored_terms={rights(m):terms[m] for m in range(1,16)},
                marginal_effects={c:dict(numerator=v,denominator=8) for c,v in zip(FLAGS,main)},
                full_minus_none=values[15]-values[0])


def summarize(records, candidates, depth):
    """One repeat, root-mover scores. Retain each cell even on incomplete support."""
    if len(candidates)!=2 or len(set(candidates))!=2 or type(depth) is not int or depth<1:
        raise ValueError('FACTORIAL_INPUT')
    cells=[]; gaps=[]; depths=set(); seen=set(); by={}
    for r in records:
        k=(r['world'],r['candidate'])
        if k in seen or r['world'] not in {rights(m) or '-' for m in range(16)} or r['candidate'] not in [None,*candidates] or r['score_pov']!='root_side_to_move' or r['depth_requested']!=depth:
            raise ValueError('FACTORIAL_RECORD')
        if r['fen'].split()[2]!=r['world'] or r['kind']!=('unrestricted' if r['candidate'] is None else 'forced'):
            raise ValueError('FACTORIAL_WORLD')
        seen.add(k);by[k]=r
    # All records must refer to the same base position and one repeat.
    base={tuple(r['fen'].split()[:2]+r['fen'].split()[3:]) for r in records}
    if len(base)>1 or len({r['repeat'] for r in records})>1:
        raise ValueError('FACTORIAL_BASE')
    def ok(r):
        return r is not None and r['depth_complete'] and type(r['depth']) is int and r['depth']>=depth and r['bound']=='none' and r['mate'] is None and type(r['cp']) is int
    for m in range(16):
        w=rights(m) or '-'; a,b=[by.get((w,c)) for c in candidates];u=by.get((w,None))
        gap=None
        if ok(a) and ok(b) and a['depth']==b['depth']:
            gap=a['cp']-b['cp'];depths.add(a['depth'])
        gaps.append(gap)
        cells.append(dict(rights=w,gap_cp=gap,forced=[a,b],unrestricted=u))
    complete=all(v is not None for v in gaps) and len(depths)==1
    if complete:
        e=effects(gaps)
        narrative=f"{candidates[0]} − {candidates[1]}의 강제 탐색 점수 차이는 캐슬링 권리 없음에서 {gaps[0]:+d} cp, 모두 있음에서 {gaps[15]:+d} cp입니다."
        narrative+=' 각 권리의 평균 한계효과(cp): '+', '.join(f'{c} {v["numerator"]/8:+g}' for c,v in e['marginal_effects'].items())+'.'
        narrative+=' 이는 관측된 후보 점수 차이의 분해이며, 전체 합법수 순위나 엔진 내부 원인의 증명은 아닙니다.'
    else:
        e=None;narrative='16개 조건 모두에서 동일 깊이의 유한 강제 탐색 점수가 확보되지 않아 권리별 효과 분해를 보류합니다.'
    return dict(schema='c3x-rights-factorial-v1',candidates=list(candidates),depth_requested=depth,
                cells=cells,status='COMPLETE_FINITE_GAPS' if complete else 'HOLD_INCOMPLETE',effects=e,
                strict_full_none_reversal=gaps[0]*gaps[15]<0 if complete else None,explanation=narrative,
                scope='finite root-mover forced CP, unrestricted observations separate; no causal search claim')
