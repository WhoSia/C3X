"""Compare source input-set churn to recorded transformer-channel changes by perspective."""
import argparse
import json
from pathlib import Path
import numpy as np
from nnue_transformer import cohort,indices


def run(bpath,cpath):
    rows=[]
    for path,kind in ((bpath,'b'),(cpath,'c')):
        for r,root,children in cohort(path,kind):
            a,b=[c['activation'] for c in r['children']]
            if a is None or b is None:continue
            # Child transformer order is opponent, then original mover.
            delta=np.abs(np.subtract(a['transform'],b['transform'])).reshape(2,768)
            changes=[len(set(indices(children[0],p))^set(indices(children[1],p))) for p in (-root.turn,root.turn)]
            kings=sum(root.b[ord(u[0])-97+8*(int(u[1])-1)].lower()=='k' for u in r['pair'])
            rows.append(dict(case=r['case'],split=r['split'],family=r['family'],king_candidates=kings,feature_churn=changes,nonzero_channels=np.count_nonzero(delta,axis=1).tolist(),mean_abs=delta.mean(axis=1).tolist(),same_stack=a['meta'][0]==b['meta'][0]))
    return dict(schema='c3x-perspective-locality-v1',order=['opponent','root_mover'],scope='paired archive descriptive; input set churn and observed channel deltas, not parameter-level cause or search value',rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('b');p.add_argument('c');p.add_argument('--output',required=True);a=p.parse_args()
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(run(a.b,a.c),f,sort_keys=True,indent=2);f.write('\n')
if __name__=='__main__':main()
