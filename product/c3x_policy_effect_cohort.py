"""Freeze a new event-header-disjoint split from the pinned TWIC1673 source.

Excludes the exact game hashes, FEN4s and event headers of the prior 24-root
split. Not a claim of independence from every historical C3X archive.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
from c3x_specificity_cohort import game_records,digest
from native_c3x_post_pair_experiment import load,COHORT_SHA

ZIP_SHA="bce9991b7b5c299ec72bb72e90252a2c99a84f47917c6b68148384523a8ae71a"
SEED="C3X-policy-effects-event-disjoint-20261207"
LIMIT=16

def select_fresh(records,prior,limit=LIMIT):
    games={r["game_hash"] for r in prior}
    fens={r["fen4"] for r in prior}
    events={r["event"].strip().casefold() for r in prior}
    result=[];per_event={}
    for r in sorted(records,key=lambda x:(digest(SEED+x["game_hash"]),x["ordinal"])):
        event=r["event"].strip().casefold()
        if (r["game_hash"] in games or r["fen4"] in fens or event in events
                or per_event.get(event,0)>=2):continue
        games.add(r["game_hash"]);fens.add(r["fen4"])
        per_event[event]=per_event.get(event,0)+1
        result.append(r)
        if len(result)==limit:break
    if len(result)!=limit:raise ValueError("POLICY_COHORT_INSUFFICIENT")
    return result

def freeze(source,prior):
    raw=Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ZIP_SHA:raise ValueError("POLICY_COHORT_SOURCE")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[n for n in z.namelist() if n.lower().endswith(".pgn")]
        if len(names)!=1 or z.testzip() is not None:raise ValueError("POLICY_COHORT_ZIP")
        pgn=z.read(names[0])
    rows=list(game_records(pgn.decode("latin-1")))
    positions=select_fresh(rows,prior["positions"])
    return {"schema":"c3x-policy-effect-cohort-v1","seed":SEED,"source_zip_sha256":ZIP_SHA,
            "prior_cohort_sha256":COHORT_SHA,"event_headers":len({r["event"].casefold() for r in positions}),
            "positions":positions}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("zip");p.add_argument("prior");p.add_argument("output")
    a=p.parse_args();result=freeze(a.zip,load(a.prior,COHORT_SHA))
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("POLICY_COHORT",json.dumps({k:v for k,v in result.items() if k!="positions"}),flush=True)
