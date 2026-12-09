"""Exact, scoped contrast evidence from pinned SF16 archives.
No new search, live assistance, or inferred semantic identity of channels.
Run from repository root with PYTHONPATH=research/active/inspector:.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
import random
import zipfile
from inspector import load, require, inspect_activation, contrast
from recover_fc1 import run as recover, infer_tail
from harness.c3x_rule_oracle import Board, legal, push, parse_move, uci, is_ep, sq

PATHS = 32

def grouped_paths(a, b, coef, head, case):
    """Mean of 16 seeded substitution orders and their reversals.
    Group squared and clipped outputs of each FC0 coordinate. Integer
    path sums telescope; order means are not exact Shapley values.
    Hybrid activations need not be reachable on a chessboard.
    """
    x, y = a['mixed0'], b['mixed0']
    delta = [u-v for u,v in zip(x,y)]
    base = b['fc1']; w = head['weights']; bias = head['bias']
    def output(z):
        return bias+sum(v*min(127,max(0,t>>6)) for v,t in zip(w,z))
    updates = [[coef[i+1][j]*delta[i]+coef[i+16][j]*delta[i+15] for j in range(32)] for i in range(15)]
    rng = random.Random(int(hashlib.sha256(case.encode()).hexdigest(),16))
    orders = []
    for _ in range(PATHS//2):
        order=list(range(15));rng.shuffle(order);orders += [order,order[::-1]]
    values=[[] for _ in range(15)]
    target=a['scalar'][0]-b['scalar'][0]
    for order in orders:
        z=base.copy(); prior=output(z); total=0
        for i in order:
            z=[v+u for v,u in zip(z,updates[i])]; now=output(z)
            values[i].append(now-prior);total+=now-prior;prior=now
        require(z==a['fc1'] and total==target,'PATH_PARITY')
    rows=[dict(group=i,sum_raw=sum(v),min_raw=min(v),max_raw=max(v),sign_varies=min(v)<0<max(v)) for i,v in enumerate(values)]
    require(sum(r['sum_raw'] for r in rows)==PATHS*target,'GROUP_PARITY')
    return dict(paths=PATHS,groups=rows,fc2_delta=target,skip_delta=a['scalar'][1]-b['scalar'][1],scope='child POV; sampled path allocation of fixed-head raw fc2 delta, not semantic causality')


def candidate_facts(board, move):
    f,t,_=move; victim=t-8*board.turn if is_ep(board,move) else t
    child=push(board,move); replies=legal(child)
    return dict(uci=uci(move),actor=board.b[f],victim=board.b[victim],victim_square=sq(victim),reply_count=len(replies),replies=sorted(map(uci,replies)),recaptures=sorted(uci(m) for m in replies if (m[1]-8*child.turn if is_ep(child,m) else m[1])==t))


def search_evidence(board, moves, children):
    j=[c['judge'] for c in children]
    for m, receipt in zip(moves,j):
        state=push(board,m)
        for u in receipt.get('pv_uci',[]):
            reply=parse_move(u); require(reply in legal(state),'PV_REPLAY'); state=push(state,reply)
    out=dict(observed=[{k:x.get(k) for k in ('kind','cp','depth','nodes','pv_uci')} for x in j],comparable=False,pv_replayed=True)
    if all(x['kind']=='CP' and type(x['cp']) is int for x in j) and j[0]['depth']==j[1]['depth']:
        out.update(comparable=True,delta_mover_cp=j[0]['cp']-j[1]['cp'])
    return out


def audit_archive(path,letter,heads,recovered):
    data,sha=load(path,letter.lower()); require(recovered['inputs_sha256'][letter.lower()]==sha,'RECOVERY_LINEAGE')
    with zipfile.ZipFile(path) as z:
        blob=z.read(f'R82{letter}_CANDIDATE_LOCK.json'); require(hashlib.sha256(blob).hexdigest()==data['candidate_sha'],'LOCK_HASH');lock=json.loads(blob)['rows']
    source={r['game_sha256']:r for r in lock};require(len(source)==len(lock)==len(data['records']),'LOCK_COUNT')
    seen=set();out=[]
    for r in data['records']:
        case=r['case'];require(case not in seen and case in source,'IDENTITY');seen.add(case);k=source[case]
        ch=r['children']; require(k['pair']==r['pair']==[c['uci'] for c in ch] and k['split']==r['split'] and k['group']==r['family'],'LOCK_JOIN')
        b=Board.parse(k['root_fen']); moves=list(map(parse_move,r['pair']));require(len(set(moves))==2 and all(m in legal(b) for m in moves),'LEGAL_PAIR')
        facts=[candidate_facts(b,m) for m in moves];p,q=facts
        same_capture=p['victim']!='.' and p['victim_square']==q['victim_square'] and p['victim']==q['victim'] and p['actor']!=q['actor']
        a,d=[c['activation'] for c in ch];search=search_evidence(b,moves,ch)
        row=dict(case=case,family=r['family'],split=r['split'],fen=k['root_fen'],pair=r['pair'],same_capture=same_capture,pawn_rook=same_capture and {p['actor'].lower(),q['actor'].lower()}=={'p','r'},facts=facts,reply_a_only=sorted(set(p['replies'])-set(q['replies'])),reply_b_only=sorted(set(q['replies'])-set(p['replies'])),search=search,static_status='HOLD_MISSING')
        if a is not None and d is not None:
            sa,sb=[inspect_activation(x,heads) for x in (a,d)];require(sa['turn']==int(r['mover_white'])==sb['turn'],'TURN')
            co=contrast(sa,sb);row.update(static_status='VERIFIED',static=co,mover_positional_delta2=-co['positional_delta2'],mover_psqt_delta=-co['psqt_delta'])
            bucket=sa['bucket']; rec=recovered['buckets'][str(bucket)]
            if bucket==sb['bucket'] and 'coefficients' in rec:
                cf=rec['coefficients'];head=heads[str(bucket)]
                for x in (a,d):require(all(x[key]==v for key,v in infer_tail(x['fc0'],cf,head).items()),'TAIL_PARITY')
                row['paths']=grouped_paths(a,d,cf,head,case)
        out.append(row)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('native_b');p.add_argument('native_c');p.add_argument('readout');p.add_argument('--output',required=True);a=p.parse_args()
    h,_=load(a.readout,'readout'); rec=recover(a.native_b,a.native_c,a.readout)
    rows=audit_archive(a.native_b,'B',h['groups'],rec)+audit_archive(a.native_c,'C',h['groups'],rec)
    with Path(a.output).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(dict(schema='c3x-contrast-reason-v1',scope='observed candidate contrast: legal board facts, exact static arithmetic, separate finite search receipts; no causal bridge claim',rows=rows),f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')

if __name__=='__main__':main()
