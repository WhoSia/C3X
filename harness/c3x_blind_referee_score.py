"""Score sealed referee labels against acquisition trajectories; never generate labels."""
import argparse, hashlib, json
from pathlib import Path
from collections import defaultdict
DIRECTIONS={'A','B','UNDETERMINED'}
JUDGES=('deep200','deep400','classical200')

def index(rows):
    if any(not isinstance(x.get('id'),str) or not x['id'] for x in rows):raise ValueError('invalid id')
    m={x['id']:x for x in rows}
    if len(m)!=len(rows):raise ValueError('duplicate id')
    return m

def labels(row):
    if any(row[k] not in DIRECTIONS for k in JUDGES):raise ValueError('bad label')
    deep=row['deep200'] if row['deep200']==row['deep400'] else 'UNDETERMINED'
    strict=deep if deep==row['classical200'] else 'UNDETERMINED'
    return dict(deep=deep,classical=row['classical200'],strict=strict)

def score(manifest,referee,acquisition):
    items,refs,traces=map(index,(manifest,referee,acquisition))
    if items.keys()!=refs.keys() or items.keys()!=traces.keys():raise ValueError('all frozen items required')
    if not items:raise ValueError('empty manifest')
    results=[]
    for ident,item in sorted(items.items()):
        root=item['root']; ls=labels(refs[ident]);steps=traces[ident]['steps']
        if not isinstance(root,str) or not root or not steps:raise ValueError('missing root or final step')
        previous=-1
        for x in steps:
            n=x['nodes']
            if type(n) is not int or n<0 or n<=previous or x['decision'] not in DIRECTIONS:raise ValueError('invalid trace')
            previous=n
        final=steps[-1]['decision']; row=dict(id=ident,root=root,final=final,final_nodes=previous,judges={})
        for judge,label in ls.items():
            eligible=label!='UNDETERMINED';resolved=final!='UNDETERMINED'
            # Earliest correct suffix, not first transient agreement.
            first=None
            if eligible and final==label:
                for x in reversed(steps):
                    if x['decision']!=label:break
                    first=x['nodes']
            row['judges'][judge]=dict(label=label,eligible=eligible,resolved=resolved,correct=eligible and final==label,wrong=eligible and resolved and final!=label,first_correct_nodes=first,missed=eligible and not resolved)
        results.append(row)
    def aggregate(rows):
        out={}
        for j in ('deep','classical','strict'):
            rr=[x['judges'][j] for x in rows];decided=sum(x['eligible'] for x in rr);resolved=sum(x['eligible'] and x['resolved'] for x in rr);wrong=sum(x['wrong'] for x in rr)
            out[j]=dict(n=len(rr),referee_decided=decided,comparable_resolved=resolved,wrong=wrong,missed=sum(x['missed'] for x in rr),resolved_referee_unknown=sum(not x['eligible'] and x['resolved'] for x in rr),error_rate=wrong/resolved if resolved else None,coverage=resolved/decided if decided else None)
        return out
    grouped=defaultdict(list)
    for r in results:grouped[r['root']].append(r)
    by_root={k:aggregate(v) for k,v in sorted(grouped.items())}
    root_equal={}
    for j in ('deep','classical','strict'):
        rr=[x[j] for x in by_root.values()]
        rates={k:[x[k] for x in rr if x[k] is not None] for k in ('error_rate','coverage')}
        root_equal[j]=dict(**{k:sum(v)/len(v) if v else None for k,v in rates.items()},error_roots=len(rates['error_rate']),coverage_roots=len(rates['coverage']),roots_with_wrong=sum(x['wrong']>0 for x in rr),roots_with_missed=sum(x['missed']>0 for x in rr))
    return dict(overall=aggregate(results),by_root=by_root,root_equal=root_equal,items=results,scope='Agreement with supplied sealed labels; not true minimax or authentication of independent referee generation. Shared root costs are not summed across items.')

def test():
    m=[dict(id=x,root='r') for x in 'abcd'];r=[dict(id=x,deep200=a,deep400=b,classical200=c) for x,a,b,c in [('a','A','A','A'),('b','B','B','A'),('c','A','B','A'),('d','B','B','B')]]
    t=[dict(id=x,steps=[dict(nodes=n,decision=d) for n,d in s]) for x,s in [('a',[(10,'B'),(20,'A')]),('b',[(20,'A')]),('c',[(20,'B')]),('d',[(20,'UNDETERMINED')])]]
    o=score(m,r,t);a=o['overall'];assert a['deep']['wrong']==1 and a['deep']['coverage']==2/3 and a['deep']['error_rate']==.5
    assert a['strict']['referee_decided']==2 and a['strict']['resolved_referee_unknown']==2 and a['strict']['missed']==1
    assert o['items'][0]['judges']['strict']['first_correct_nodes']==20
    for args in ((m,r[:-1],t),(m,r,t+[t[0]]),(m,r,[dict(id='a',steps=[dict(nodes=20,decision='A'),dict(nodes=10,decision='A')])]+t[1:])):
        try:score(*args)
        except ValueError:pass
        else:raise AssertionError('fail closed')
    # Regression for transient agreement, reentry and duplicate costs.
    mm=[dict(id='x',root='r')];rr=[dict(id='x',deep200='A',deep400='A',classical200='A')]
    def trace(seq):return [dict(id='x',steps=[dict(nodes=n,decision=d) for n,d in seq])]
    for end in ('B','UNDETERMINED'):
        assert score(mm,rr,trace([(10,'A'),(20,end)]))['items'][0]['judges']['deep']['first_correct_nodes'] is None
    assert score(mm,rr,trace([(10,'A'),(20,'B'),(30,'A'),(40,'A')]))['items'][0]['judges']['deep']['first_correct_nodes']==30
    for args in ((mm,rr,trace([(10,'B'),(10,'A')])),([],[],[])):
        try:score(*args)
        except ValueError:pass
        else:raise AssertionError('fail closed')
    mm2=[dict(id=x,root='r1' if x!='c' else 'r2') for x in 'abc'];rr2=[dict(id=x,deep200='A',deep400='A',classical200='A') for x in 'abc'];tt2=[dict(id=x,steps=[dict(nodes=1,decision='A' if x!='c' else 'B')]) for x in 'abc']
    z=score(mm2,rr2,tt2);assert z['overall']['deep']['error_rate']==1/3 and z['root_equal']['deep']['error_rate']==.5 and z['root_equal']['deep']['roots_with_wrong']==1
    return {'synthetic_checks':12,'native_referee_executed':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest');p.add_argument('--referee');p.add_argument('--referee-sha256');p.add_argument('--acquisition');p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:print(json.dumps(test()));return
    if not all((a.manifest,a.referee,a.referee_sha256,a.acquisition)):p.error('all inputs required')
    b=Path(a.referee).read_bytes()
    if hashlib.sha256(b).hexdigest()!=a.referee_sha256:raise ValueError('referee digest mismatch')
    print(json.dumps(score(json.loads(Path(a.manifest).read_text()),json.loads(b),json.loads(Path(a.acquisition).read_text())),indent=2))
if __name__=='__main__':main()
