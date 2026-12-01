"""R71: shared two-response budget; exposed R70 only, no new engine queries."""
import argparse
import hashlib
import itertools
import json
import zipfile
from fractions import Fraction
from math import comb
from pathlib import Path

SOURCE = '6b7093e217af95f68b2d47518d0371a04d5ba049217eb296a7b53d54329437e5'
GOALS = ('central', 'material', 'mobility')
METHODS = ('engine', 'lexical', 'joint_geometry', 'joint_hybrid', 'outcome_oracle')


def require(condition, label):
    if not condition:
        raise ValueError(label)


def certified(c, g):
    return c['enumerated'] == c['eligible'] > 0 and c['hits'][g] == 0


def capacity(c, g):
    return Fraction(c['hits'][g], c['eligible']) if c['eligible'] else Fraction(1)


def objective(portfolio, caps):
    zero = sum(any(certified(caps[v], g) for v in portfolio) for g in GOALS)
    worst_first = sorted((min(capacity(caps[v], g) for v in portfolio) for g in GOALS), reverse=True)
    return (-zero, tuple(worst_first), tuple(portfolio))


def select(keys, ranked, caps):
    keys = sorted(keys)
    k = min(2, len(keys))
    require(k > 0 and len(ranked) == k and len(set(ranked)) == k and set(ranked) <= set(keys), 'selection identity')
    require(set(caps) == set(keys), 'capacity support')
    pairs = list(itertools.combinations(keys, k))
    return {'engine': tuple(ranked), 'lexical': tuple(keys[:k]),
            'joint_geometry': min(pairs, key=lambda p: objective(p, caps)),
            'joint_hybrid': min((p for p in pairs if ranked[0] in p), key=lambda p: objective(p, caps))}


def failures(rows, keys):
    return {g: {v for v in keys if rows[v]['goals'] is not None and g not in rows[v]['goals']} for g in GOALS}


def eval_prefix(p):
    keys, rows, caps = p['legal'], p['rows'], p['capacities']
    require(len(keys) == len(set(keys)) and set(rows) == set(caps) == set(keys), 'source support')
    k = min(2, len(keys))
    require(k > 0, 'empty source')
    for v in keys:
        c, row = caps[v], rows[v]
        require(0 <= c['eligible'] <= c['enumerated'] and all(0 <= c['hits'][g] <= c['eligible'] for g in GOALS), 'capacity bounds')
        if row['goals'] is not None:
            require(c['eligible'] > 0 and row['own'] is not None and set(row['goals']) <= set(GOALS), 'eligible outcome')
            require(all(c['hits'][g] > 0 for g in row['goals']), 'impossible observed achievement')
        for g in GOALS:
            if certified(c, g):
                require(row['goals'] is not None and g not in row['goals'], 'structural certificate violation')
    choices = select(keys, p['ranked'], caps)
    fail = failures(rows, keys)
    # Outcomes may enter only this diagnostic upper ceiling, never the selectors.
    pairs = itertools.combinations(sorted(keys), k)
    choices['outcome_oracle'] = min(pairs, key=lambda q: (-sum(bool(set(q)&fail[g]) for g in GOALS), q))
    result = {'case':p['case'], 'root':p['root'], 'root_san':p['root_san'], 'first':p['first'], 'legal':len(keys),
              'refutable':[g for g in GOALS if fail[g]],
              'random_expected':str(sum((1-Fraction(comb(len(keys)-len(fail[g]),k) if len(keys)-len(fail[g])>=k else 0,comb(len(keys),k)) for g in GOALS),Fraction(0))),
              'geometry_moves':sum(c['enumerated'] for c in caps.values()),
              'certificate_goal_reply_pairs':sum(certified(c,g) for c in caps.values() for g in GOALS),
              'zero_with_possible_terminal':sum(c['eligible']>0 and c['hits'][g]==0 and c['eligible']<c['enumerated'] for c in caps.values() for g in GOALS),
              'structurally_refutable':[g for g in GOALS if any(certified(c,g) for c in caps.values())],
              'methods':{}, 'r70_unions':{}}
    for m, q in choices.items():
        require(len(q)==k and len(set(q))==k and set(q)<=set(keys), 'portfolio support')
        hits = [g for g in GOALS if set(q)&fail[g]]
        certified_goals = [g for g in GOALS if any(certified(caps[v],g) for v in q)]
        result['methods'][m]={'selected':list(q),'detected':hits,'certified':certified_goals,
                              'missed':[g for g in GOALS if fail[g] and g not in hits],
                              'false_unanimity':[g for g in GOALS if fail[g] and all(rows[v]['goals'] is not None and g in rows[v]['goals'] for v in q)],
                              'final_nodes':sum(rows[v]['nodes'] for v in q)}
    for m in ('engine','lexical','geometry','hybrid'):
        q=set(v for g in GOALS for v in p['goals'][g]['methods'][m]['selected'])
        result['r70_unions'][m]={'distinct_replies':len(q),'nodes':sum(rows[v]['nodes'] for v in q)}
        for g in GOALS:
            record=p['goals'][g]['methods'][m]
            require(record['detected']==bool(set(record['selected'])&fail[g]), 'R70 detection recount mismatch')
    return result


def run(path):
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None and z.namelist()==['R70_RESULTS.json'], 'source ZIP')
        raw=z.read('R70_RESULTS.json')
    require(hashlib.sha256(raw).hexdigest()==SOURCE,'source SHA')
    d=json.loads(raw)
    prefixes=d['prefixes']
    require(len(prefixes)==24 and all(p['status']=='OBSERVED' for p in prefixes),'frozen prefixes')
    records=[eval_prefix(p) for p in prefixes]
    require(sum(r['legal'] for r in records)==722 and sum(len(r['refutable']) for r in records)==48,'R70 aggregate recount')
    summary={'prefixes':len(records),'refutable':sum(len(r['refutable']) for r in records),
             'random_expected':str(sum((Fraction(r['random_expected']) for r in records),Fraction(0))),
             'structural_certificates':sum(r['certificate_goal_reply_pairs'] for r in records),
             'zero_with_possible_terminal':sum(r['zero_with_possible_terminal'] for r in records),
             'structurally_refutable':sum(len(r['structurally_refutable']) for r in records),
             'geometry_moves':sum(r['geometry_moves'] for r in records),
             'methods':{m:{'detected':sum(len(r['methods'][m]['detected']) for r in records),
                            'missed':sum(len(r['methods'][m]['missed']) for r in records),
                            'false_unanimity':sum(len(r['methods'][m]['false_unanimity']) for r in records),
                            'certified':sum(len(r['methods'][m]['certified']) for r in records),
                            'final_nodes':sum(r['methods'][m]['final_nodes'] for r in records),
                            'by_goal':{g:sum(g in r['methods'][m]['detected'] for r in records) for g in GOALS}} for m in METHODS},
             'r70_union':{m:{'distinct_replies':sum(r['r70_unions'][m]['distinct_replies'] for r in records),
                            'final_nodes':sum(r['r70_unions'][m]['nodes'] for r in records)} for m in ('engine','lexical','geometry','hybrid')}}
    return {'scope':'R70 exposed, shared budget per prefix; structural certificates local only; outcome oracle diagnostic only','source':SOURCE,'summary':summary,'prefixes':records}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('out')
    args=parser.parse_args()
    result=run(args.source)
    out=Path(args.out)
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result['summary'],indent=2,sort_keys=True))
    print('SHA256',hashlib.sha256(out.read_bytes()).hexdigest())
