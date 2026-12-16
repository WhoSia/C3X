"""Validate supplied SF16 evaluation receipts and produce a scoped explanation.

This checks arithmetic, not receipt authenticity or native search execution.
"""
import argparse
import json
import re
from fractions import Fraction
from pathlib import Path
from nnue_eval_contrast import contrast
from nnue_outer_eval import SOURCE

NETWORK = '5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b'
LABELS = {'psqt':'PSQT','positional':'신경망 위치 출력','psq':'기존 PSQ',
          'non_pawn_material':'비폰 기물량','optimism':'Optimism','rule50':'Rule50'}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def explain(receipt):
    require(receipt.get('schema')=='c3x-sf16-outer-pair-v1', 'OUTER_RECEIPT_SCHEMA')
    require(receipt.get('source_commit')==SOURCE and receipt.get('network_sha256')==NETWORK,
            'OUTER_RECEIPT_SOURCE')
    binary=receipt.get('engine_sha256')
    require(isinstance(binary,str) and re.fullmatch('[0-9a-f]{64}',binary), 'OUTER_RECEIPT_BINARY')
    rows=receipt.get('candidates')
    require(isinstance(rows,list) and len(rows)==2 and all(isinstance(r,dict) for r in rows), 'OUTER_RECEIPT_PAIR')
    names=[r.get('move_uci') for r in rows]
    require(all(isinstance(u,str) and re.fullmatch('[a-h][1-8][a-h][1-8][qrbn]?',u) for u in names)
            and names[0]!=names[1], 'OUTER_RECEIPT_MOVES')
    pov=receipt.get('side_to_move')
    require(pov in ('white','black') and all(r.get('side_to_move')==pov for r in rows), 'OUTER_RECEIPT_POV')
    require(all(type(r.get('observed_final_internal_value')) is int and isinstance(r.get('inputs'),dict)
                for r in rows), 'OUTER_RECEIPT_ENDPOINT')
    result=contrast(rows[0]['inputs'],rows[1]['inputs'],perspective=pov)
    if result['status'] != 'RECONSTRUCTED_ARITHMETIC':
        return {'status':'HOLD','reason':result['reason'],'moves':names}
    actual=[e['final_internal_value'] for e in result['endpoints']]
    if actual != [r['observed_final_internal_value'] for r in rows]:
        return {'status':'HOLD','reason':'OUTER_RECEIPT_VALUE_MISMATCH','moves':names}
    return {'schema':'c3x-outer-explanation-v1','status':'SUPPLIED_RECEIPT_ARITHMETIC_MATCH',
            'moves':names,'engine_sha256':binary,'network_sha256':NETWORK,
            'contrast':result,'native_trace_authentication':'UNVERIFIED',
            'move_selection_causality':'UNVERIFIED'}


def markdown(report):
    if report['status']=='HOLD':
        return '평가 해설 보류: '+report['reason']+'\n'
    r=report['contrast']; a,b=report['moves']; d=r['denominator']
    lines=['# Stockfish 16 — 평가 차이의 산술적 해설','',
           f'후보 A: {a}, 후보 B: {b}. 두 입력의 평가 관점: {r["perspective"]} (착수 차례).',
           f'제공된 최종 내부 평가값의 차이 A−B: {r["gap"]:+d}. UCI cp가 아니다.', '',
           '| 계산 변수 | 정확한 기여도 | 교체 순서별 최소~최대 |', '| --- | ---: | ---: |']
    for k,g in r['groups'].items():
        if g['min'] or g['max']:
            lines.append(f'| {LABELS[k]} | {Fraction(g["numerator"],d)} | {g["min"]} ~ {g["max"]} |')
    if lines[-1].startswith('| ---'):
        lines.append('| 확인된 기여도 차이 없음 | 0 | 0 ~ 0 |')
    lines += ['', '같은 평가 차이를 계산 단계별로 분해하면 다음과 같다. 위 표와 별개의 분해이므로 두 표를 합산하지 않는다.', '',
              '| 계산 단계 | A−B | 직전 단계 대비 변화 |','| --- | ---: | ---: |']
    for x in r['waterfall']:
        lines.append(f'| {x["stage"]} | {x["gap"]:+d} | {x["increment"]:+d} |')
    lines += ['', '제공 기록과 독립 구현의 산술적 일치만 확인했다. 엔진 실행 출처, 합법수·국면의 일치, 내부 계산의 실제 발생 여부, 탐색에서 이 값이 착수 결정에 미친 영향은 검증하지 않았다. 입력 교체는 합법적인 체스 반사실을 뜻하지 않는다.','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('receipt',type=Path); p.add_argument('--format',choices=('json','markdown'),default='markdown')
    args=p.parse_args()
    with args.receipt.open('rb') as f: raw=f.read(1024*1024+1)
    require(len(raw)<=1024*1024,'OUTER_RECEIPT_SIZE')
    result=explain(json.loads(raw))
    print(json.dumps(result,ensure_ascii=False,allow_nan=False) if args.format=='json' else markdown(result))
    return int(result['status']=='HOLD')


if __name__=='__main__': raise SystemExit(main())
