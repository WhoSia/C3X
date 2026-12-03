"""R71-B1: separate constructive certificates from incremental selection."""
import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path
import zipfile
from r71_shared_portfolio import SOURCE, GOALS, certified, select, failures, require


def certificate_first(keys, ranked, caps):
    """Shared k budget; maximize covered certificate goals, then preserve engine rank."""
    keys=sorted(keys)
    k=min(2,len(keys))
    require(k>0 and len(ranked)==k and len(set(ranked))==k and set(ranked)<=set(keys),"rank identity")
    def obj(q):
        return (-sum(any(certified(caps[v],g) for v in q) for g in GOALS),
                tuple(-int(v in q) for v in ranked),q)
    return min(itertools.combinations(keys,k),key=obj)


def choices(keys,ranked,caps):
    out=select(keys,ranked,caps)
    out["certificate_first"]=certificate_first(keys,ranked,caps)
    return out


def compare(p,selected=None):
    keys=p["legal"];caps=p["capacities"];rows=p["rows"]
    require(len(set(keys))==len(keys) and set(keys)==set(caps)==set(rows),"support")
    if selected is None:selected=choices(keys,p["ranked"],caps)
    for q in selected.values():
        require(len(q)==min(2,len(keys)) and len(q)==len(set(q)) and set(q)<=set(keys),"portfolio support")
    fail=failures(rows,keys)
    records=[]
    for g in GOALS:
        cert={v for v in keys if certified(caps[v],g)}
        require(cert<=fail[g],"certificate violated")
        if not fail[g]:continue
        records.append({"goal":g,"stratum":"certificate" if cert else "no_certificate",
                        "certificates":sorted(cert),"failure_count":len(fail[g]),
                        "detected":{m:bool(set(q)&fail[g]) for m,q in selected.items()},
                        "selected_certificate":{m:bool(set(q)&cert) for m,q in selected.items()}})
    return {"case":p["case"],"root":p["root"],"first":p["first"],"records":records,
            "portfolios":{m:list(q) for m,q in selected.items()},
            "final_nodes":{m:sum(rows[v]["nodes"] for v in q) for m,q in selected.items()}}


def summary(prefixes):
    strata=collections.defaultdict(collections.Counter)
    for p in prefixes:
        for r in p["records"]:
            s=strata[r["stratum"]];s["N"]+=1
            for m,v in r["detected"].items():s[m]+=v
    return {s:dict(c) for s,c in sorted(strata.items())}


def run(path):
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None and z.namelist()==["R70_RESULTS.json"],"R70 archive")
        raw=z.read("R70_RESULTS.json")
    require(hashlib.sha256(raw).hexdigest()==SOURCE,"R70 SHA")
    d=json.loads(raw)
    prefixes=[compare(p) for p in d["prefixes"]]
    s=summary(prefixes)
    require(s["certificate"]["N"]==31 and s["no_certificate"]["N"]==17,"strata recount")
    return {"scope":"exposed R70 reanalysis, no new native queries","source":SOURCE,"summary":s,"prefixes":prefixes}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source");p.add_argument("out");a=p.parse_args()
    data=run(a.source);out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    print("R71_B1",json.dumps(data["summary"],sort_keys=True),hashlib.sha256(out.read_bytes()).hexdigest())
