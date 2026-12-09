"""Quantify possible vs persistent branch-exclusive stationary actions.
Input is the exact conditional-action-space result, not a search or policy.
"""
import argparse, hashlib, json
from collections import Counter

def actions(row, side):
    return {tuple(x) for x in row[side+'_only']}

def profile(root):
    rows=root['rows']
    if len(rows)!=root['matched'] or root['matched']+root['unequal_reply_effect']!=root['common'] or len({r['reply'] for r in rows})!=len(rows):raise ValueError('invalid response partition')
    full=root['immediate_equal'] and root['matched']==root['common'] and bool(rows)
    result=dict(id=root['id'],family=root['family'],split=root['split'],full_support=full,matched=len(rows),common=root['common'])
    for side in ('a','b'):
        sets=[actions(r,side) for r in rows]
        # Empty support is unknown, never vacuous universal evidence.
        possible=set.union(*sets) if sets else set()
        persistent=set.intersection(*sets) if sets else set()
        result[side]=dict(possible=sorted(possible,key=repr),persistent=sorted(persistent,key=repr))
    return result

def aggregate(rows):
    def count(r,k):return sum(len(r[s][k]) for s in ('a','b'))
    return dict(roots=len(rows),with_any=sum(bool(count(r,'possible')) for r in rows),with_persistent=sum(bool(count(r,'persistent')) for r in rows),full_scope=sum(r['full_support'] for r in rows),full_persistent=sum(r['full_support'] and bool(count(r,'persistent')) for r in rows),contingent_only=sum(bool(count(r,'possible')) and not count(r,'persistent') for r in rows),union=sum(count(r,'possible') for r in rows),intersection=sum(count(r,'persistent') for r in rows))

def self_test():
    root=dict(id='fixture',family='fixture',split='test',immediate_equal=True,matched=2,common=2,unequal_reply_effect=0,rows=[dict(reply='x',a_only=[[1],[2]],b_only=[]),dict(reply='y',a_only=[[2],[3]],b_only=[[4]])])
    a=profile(root);assert set(a['a']['possible'])=={(1,),(2,),(3,)} and a['a']['persistent']==[(2,)] and a['full_support']
    root.update(matched=2,common=3,unequal_reply_effect=1);assert not profile(root)['full_support']
    root.update(matched=0,common=0,unequal_reply_effect=0,rows=[]);assert not profile(root)['full_support'] and not profile(root)['a']['persistent']
    root.update(common=1)
    try:profile(root)
    except ValueError:pass
    else:raise AssertionError('partition must fail closed')

def main():
    p=argparse.ArgumentParser();p.add_argument('result');p.add_argument('--sha256',required=True);a=p.parse_args();self_test()
    with open(a.result,'rb') as f:blob=f.read()
    if hashlib.sha256(blob).hexdigest()!=a.sha256:raise ValueError('source digest')
    rows=[profile(r) for r in json.loads(blob)['rows'] if r['split'] in ('test','external_test') and r['neural_support'] and r['immediate_equal']]
    print(json.dumps(dict(summary={k:aggregate([r for r in rows if k=='all' or r['split']==k]) for k in ('test','external_test','all')},rows=rows),separators=(',',':')))
if __name__=='__main__':main()
