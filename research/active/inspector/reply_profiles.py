"""Archived opponent reply profiles: separate counts from actor-specific options.
No fresh legal replay or strategic/search-causal inference.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

ARCHIVE = '3816062d4199cea17ea0611eb4094aee60b051d11c37918bb9356b11d5f080fd'
MEMBER = '59948dc7d27cd42ec21ae4d6054c76f9735c5c6cf1aa2be857b4ca80582d3877'
MOVE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?\Z')


def require(ok, label):
    if not ok:
        raise ValueError(label)


def root_pieces(fen):
    fields = fen.split()
    require(len(fields) == 6 and fields[1] in ('w', 'b'), 'FEN')
    ranks = fields[0].split('/')
    require(len(ranks) == 8, 'FEN_RANKS')
    pieces = {}
    for y, rank in enumerate(reversed(ranks), 1):
        cells = ''.join('.'*int(p) if p in '12345678' else p for p in rank)
        require(len(cells) == 8 and set(cells) <= set('.PNBRQKpnbrqk'), 'FEN_CELLS')
        for x, p in enumerate(cells):
            if p != '.':
                pieces['abcdefgh'[x]+str(y)] = p
    return pieces, fields[1] == 'w'


def profile(row):
    pieces, white = root_pieces(row['fen'])
    facts = row['facts']
    require(len(facts) == 2 and [f['uci'] for f in facts] == row['pair'], 'PAIR')
    sets = []
    for f in facts:
        require(MOVE.fullmatch(f['uci']) and pieces.get(f['uci'][:2]) == f['actor'] and f['actor'].isupper() == white, 'ACTOR')
        replies = f['replies']; s = set(replies)
        require(len(s) == len(replies) == f['reply_count'], 'COUNT')
        # Opponent pieces retain their root source square after the mover's one move;
        # captured opponents cannot reply. Includes EP via archived victim_square.
        for u in s:
            require(MOVE.fullmatch(u) and u[:2] in pieces and pieces[u[:2]].isupper() != white, 'REPLY_ACTOR')
            require(not (f['victim'] != '.' and u[:2] == f['victim_square']), 'CAPTURED_ACTOR')
        sets.append(s)
    a,b = sets; ao,bo = a-b,b-a
    require(sorted(ao) == row['reply_a_only'] and sorted(bo) == row['reply_b_only'], 'DIFF')
    actors = []
    for src in sorted({u[:2] for u in a|b}):
        x,y = {u for u in a if u[:2]==src}, {u for u in b if u[:2]==src}
        if x != y:
            actors.append(dict(square=src,piece=pieces[src],a=len(x),b=len(y),a_only=sorted(x-y),b_only=sorted(y-x)))
    gap = len(a)-len(b); churn = len(ao)+len(bo)
    actor_l1 = sum(abs(x['a']-x['b']) for x in actors)
    type_delta = {p: sum(x['a']-x['b'] for x in actors if x['piece'].lower()==p) for p in 'pnbrqk'}
    type_l1 = sum(map(abs,type_delta.values()))
    require(sum(type_delta.values()) == gap and abs(gap) <= type_l1 <= actor_l1 <= churn, 'DECOMPOSITION')
    # Identity: set churn = net count + cancellation across type, actor, destination.
    parts = dict(net=abs(gap), between_types=type_l1-abs(gap), between_actors=actor_l1-type_l1, within_actor=churn-actor_l1)
    require(sum(parts.values()) == churn, 'SUM')
    search = row['search']['observed']; first = []
    for obs, s, exclusive in zip(search,sets,(ao,bo)):
        pv = obs.get('pv_uci') or []
        u = pv[0] if pv else None
        require(u is None or u in s, 'PV_FIRST_REPLY')
        first.append(dict(uci=u,exclusive=u in exclusive if u else None))
    return dict(case=row['case'],family=row['family'],split=row['split'],fen=row['fen'],pair=row['pair'],reply_gap=gap,churn=churn,parts=parts,type_delta=type_delta,actors=actors,first_reply=first)


def run(path):
    with Path(path).open('rb') as f:
        raw=f.read(8*1024*1024+1)
    require(len(raw)<=8*1024*1024 and hashlib.sha256(raw).hexdigest()==ARCHIVE,'ARCHIVE_SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.getinfo('result.json').file_size<=32*1024*1024,'SIZE'); blob=z.read('result.json')
    require(hashlib.sha256(blob).hexdigest()==MEMBER,'MEMBER_SHA')
    d=json.loads(blob); require(d['schema']=='c3x-contrast-reason-v1','SCHEMA')
    rows=[profile(r) for r in d['rows']];require(len(rows)==len({r['case'] for r in rows})==576,'COVERAGE')
    summary={}
    for split in ('all','train','test','external_test'):
        s=[r for r in rows if split=='all' or r['split']==split]; p=Counter()
        for r in s:p.update(r['parts'])
        pv=[v for r in s for v in r['first_reply'] if v['uci'] is not None]
        summary[split]=dict(n=len(s),changed=sum(r['churn']>0 for r in s),equal_count_changed=sum(r['churn']>0 and r['reply_gap']==0 for r in s),parts=dict(p),observed_first_replies=len(pv),exclusive_first_replies=sum(v['exclusive'] for v in pv))
    return dict(schema='c3x-reply-profiles-v1',scope='archived legal reply sets; actor decomposition, not search causality or new engine execution',summary=summary,rows=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('contrast');p.add_argument('--output',required=True);a=p.parse_args()
    result=run(a.contrast)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
