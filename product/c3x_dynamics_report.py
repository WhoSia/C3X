"""Compare measured concept trajectories in existing Stockfish forced-root PVs.

No extra search. Geometry is separate from engine score or causal attribution.
The replay port keeps the deterministic summary independently testable.
"""
if __package__:
    from .c3x_concept_transition import snapshot
else:
    from c3x_concept_transition import snapshot


def summarize(values, horizon):
    if not 0 <= horizon < len(values):
        raise ValueError('DYNAMICS_HORIZON')
    path = [v-values[0] for v in values[:horizon+1]]
    return {'trajectory': path, 'net': path[-1], 'peak': max(path),
            'trough': min(path), 'exposure': sum(path[1:]),
            'first_gain_ply': next((i for i, v in enumerate(path) if v > 0), None)}


def _paired_pv(report):
    rows = report.get('root_candidates', [])
    if len(rows) != 2 or rows[0].get('move_uci') == rows[1].get('move_uci'):
        return None
    for request in sorted(report.get('forced_root_depths', []), reverse=True):
        records = [r.get('forced_root_evaluations', {}).get(str(request), {}) for r in rows]
        depths = [r.get('depth') for r in records]
        if type(depths[0]) is not int or depths[0] != depths[1] or depths[0] < request:
            continue
        lines = [r.get('pv_uci') for r in records]
        if all(isinstance(pv, list) and 0 < len(pv) <= 8 and
               all(isinstance(u, str) for u in pv) and pv[0] == row.get('move_uci')
               for pv, row in zip(lines, rows)):
            return request, depths[0], lines, [r.get('bound') for r in records]
    return None


def analyze(report, replay):
    chosen = _paired_pv(report)
    if chosen is None:
        return {'status': 'HOLD', 'reason': 'NO_MATCHED_FORCED_PV'}
    request, depth, lines, bounds = chosen
    states = [replay(line) for line in lines]
    if any(len(s) != len(pv)+1 for s,pv in zip(states,lines)) or states[0][0] != states[1][0]:
        raise ValueError('DYNAMICS_REPLAY_IDENTITY')
    lengths = [len(pv) for pv in lines]
    horizon = min(lengths)
    result = []
    for seq in states:
        facts = [snapshot(s) for s in seq[:horizon+1]]
        result.append({'bishop': {p: summarize([f['bishop_targets'][p] for f in facts], horizon)
                                  for p in ('B','b')},
                       'pawn_contact': summarize([len(f['contacts']) for f in facts], horizon),
                       'open_file': summarize([len(f['open_files']) for f in facts], horizon),
                       'inventory_delta': {p: facts[-1]['material'][p]-facts[0]['material'][p]
                                           for p in facts[0]['material']}})
    return {'schema':'c3x-product-concept-dynamics-v1','status':'OBSERVED_PREFIX',
            'requested_depth':request,'reported_depth':depth,'bounds':bounds,
            'pv_uci':lines,'observed_plies':lengths,'common_plies':horizon,
            'paths':result,'neural_causality':'UNVERIFIED',
            'scope':'same reported depth; finite observed PV prefixes; geometric targets are not legal mobility or evaluation'}


def from_board(board, report):
    if report.get('input_fen') != board.fen(en_passant='fen'):
        raise ValueError('DYNAMICS_ROOT_IDENTITY')
    def replay(line):
        b = board.copy(stack=True)
        def occupancy():
            return ''.join(b.piece_at(i).symbol() if b.piece_at(i) else '.' for i in range(64))
        states = [occupancy()]
        for u in line:
            move = b.parse_uci(u)
            if move not in b.legal_moves:
                raise ValueError('DYNAMICS_ILLEGAL_PV')
            b.push(move)
            states.append(occupancy())
        return states
    try:
        return analyze(report, replay)
    except ValueError:
        return {'status':'HOLD','reason':'PV_REPLAY_OR_MEASUREMENT_FAILED'}


def markdown(data):
    lines = ['## 6. 관측 수순에서의 체스 개념 변화', '']
    if data['status'] != 'OBSERVED_PREFIX':
        return '\n'.join(lines+['같은 보고 깊이의 두 합법 PV를 확인하지 못해 수순 비교를 보류한다.', ''])
    a,b = data['paths']
    lines += [f"요청 깊이 {data['requested_depth']}, 보고 깊이 {data['reported_depth']}, 공통 {data['common_plies']}반수만 비교한다.",
              f"관측 PV 길이 A/B: {data['observed_plies'][0]}/{data['observed_plies'][1]}반수. 평가 경계 표기 A/B: {data['bounds'][0]}/{data['bounds'][1]}.",
              f"- A: `{' '.join(data['pv_uci'][0])}`",
              f"- B: `{' '.join(data['pv_uci'][1])}`", '',
              '| 지표 | A 최종 변화 | B 최종 변화 | A 누적 변화 | B 누적 변화 |',
              '| --- | ---: | ---: | ---: | ---: |']
    for label,x,y in [('백 비숍 대상 칸',a['bishop']['B'],b['bishop']['B']),
                      ('흑 비숍 대상 칸',a['bishop']['b'],b['bishop']['b']),
                      ('폰 접촉 쌍',a['pawn_contact'],b['pawn_contact']),
                      ('열린 파일',a['open_file'],b['open_file'])]:
        if x['trajectory'] != y['trajectory']:
            lines.append(f"| {label} | {x['net']:+d} | {y['net']:+d} | {x['exposure']:+d} | {y['exposure']:+d} |")
    if lines[-1].startswith('| ---'):
        lines.append('| 측정 수순에서 구별되는 궤적 없음 | — | — | — | — |')
    if a['inventory_delta'] != b['inventory_delta']:
        lines += ['', '공통 길이 끝의 기물 구성 변화(승격 포함):']
        for p in a['inventory_delta']:
            x,y = a['inventory_delta'][p],b['inventory_delta'][p]
            if x != y:
                lines.append(f'- {p}: A {x:+d}, B {y:+d}')
    lines += ['', '누적 변화는 시작 위치 대비 변화량의 반수별 합이다. 비숍 대상 칸은 기하학적 측정이며 핀·체크에 따른 합법수 제한과 평가값을 뜻하지 않는다.',
              '관측 PV는 강제된 미래가 아니며, NNUE가 이 개념 때문에 수를 선호했다는 인과 설명은 아직 확인하지 못했다.', '']
    return '\n'.join(lines)
