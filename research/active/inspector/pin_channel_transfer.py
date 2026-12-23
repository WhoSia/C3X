"""Exploratory circuit follow-up to the recorded absolute-pin screen.

Target: Circuits. Learned sentence at stake: the network can carry different
pin-related changes for immobile vs still-mobile victims. Outcomes of initial
screen already exposed; this is not a preregistered confirmation. Before
channel evaluation: select 32 by greatest signed restoration of positional
value on B immobile or mobile separately. Swap each subset of transformer
products from each of the two matched unpinned boards into the pinned board,
recompute dense tail exactly; average the two effects. On C compare within
and across strata; 200 C dose-matched sets (not outcome matched), and identical
operation on the pair of unpinned controls. Report raw signed change; absolute
overlaps and raw placebo. No interpretation as intrinsic pin detectors.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import loose_units as L
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require

TOP=32


class Pair:
    def __init__(self,net,a,b):
        ta,tb=[T.transform(Board.parse(f),net.bias,net.w,net.psqt) for f in (a,b)]
        require(ta["bucket"]==tb["bucket"],"STACK")
        self.net,self.stack=net,ta["bucket"]
        xa,xb=np.array([ta["transform"],tb["transform"]],dtype=np.int64)
        self.d=xb-xa
        self.w=net.stacks[self.stack][0][1]
        self.fc=net.fc0(xa[None],self.stack)[0]
        self.base=int(net.tail(self.fc[None],self.stack)[0])
        self.other=int(net.tail(net.fc0(xb[None],self.stack),self.stack)[0])
        require(int(self.apply([np.arange(1536)])[0])==self.other-self.base,"ALL_SWAP")

    def alone(self):
        return self.net.tail(self.fc[None]+(self.w*self.d).T,self.stack)-self.base

    def apply(self,groups):
        fc=np.stack([self.fc+self.w[:,g]@self.d[g] for g in groups])
        return self.net.tail(fc,self.stack)-self.base


def samples(net,rows):
    return [(r["mobility"][0]==0,[Pair(net,r["fens"][0],f) for f in r["fens"][1:]],
             Pair(net,r["fens"][1],r["fens"][2])) for r in rows]


def groupdata(rows,immobile):
    return [r for r in rows if r[0]==immobile]


def mean_single(rows):
    return np.mean([np.mean([p.alone() for p in pairs],axis=0) for _,pairs,_ in rows],axis=0)


def evaluate(train,test):
    groups={str(i):groupdata(train,i) for i in (True,False)}
    sets={k:np.argsort(-mean_single(rows),kind="stable")[:TOP] for k,rows in groups.items() if len(rows)>=20}
    table={}
    for i in (True,False):
        rows=groupdata(test,i)
        if len(rows)<20:continue
        dose=np.mean([np.abs(p.d) for _,pairs,_ in rows for p in pairs],axis=0)
        table[str(i)]={"n":len(rows)}
        for k,s in sets.items():
            rng=np.random.default_rng(20261223)
            gs=[s]+[L.matched(s,dose,rng) for _ in range(200)]
            actual=np.mean([np.mean([p.apply(gs) for p in pairs],axis=0) for _,pairs,_ in rows],axis=0)
            placebo=np.array([p.apply([s])[0] for _,_,p in rows])
            table[str(i)][k]={"restored_raw":float(actual[0]),"control_95_raw":float(np.percentile(actual[1:],95)),
                              "placebo_mean_raw":float(placebo.mean()),"placebo_abs_raw":float(np.abs(placebo).mean())}
    return {"sets":{k:s.tolist() for k,s in sets.items()},"table":table,
            "overlap":int(len(set(sets["True"])&set(sets["False"]))) if len(sets)==2 else None}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("net",type=Path);p.add_argument("rows",type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    raw=a.net.read_bytes();require(hashlib.sha256(raw).hexdigest()==NETWORK,"NETWORK_SHA")
    net=L.Net(raw);contents=a.rows.read_bytes();data=json.loads(contents)
    out=evaluate(samples(net,data["b"]["rows"]),samples(net,data["c"]["rows"]))
    out["rows_sha"]=hashlib.sha256(contents).hexdigest()
    with a.output.open("x") as f:json.dump(out,f)
    print(json.dumps(out,indent=2))


if __name__=="__main__":main()
