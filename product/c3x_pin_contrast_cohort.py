"""Freeze concrete pin contrasts before any engine readout.

Use exact event/game/FEN exclusions from both existing TWIC1673 cohorts.
At most 600 hash-ranked eligible roots scanned; at most two per event;
one contrast per root. Partial support is a recorded outcome, not a reason
to loosen constraints or select on engine scores.
"""
import argparse,collections,hashlib,io,json,zipfile
from pathlib import Path
import chess
from c3x_specificity_cohort import game_records,digest
from c3x_pin_contrast import contrasts
from c3x_policy_effect_cohort import ZIP_SHA

PRIOR="6179b6003a58132a092a5a4e8d4682cc1660d16f4d6e188496827eb967d090a4"
POLICY="8b18adcb7f3cd0d83972fef0f900bfb167caf31184d536d7359332569f142d16"
SALT="C40|knight-pin|20261207|"
LIMIT=32
SCAN=600

def load(p,sha):
    raw=Path(p).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("PIN_SOURCE_HASH")
    return json.loads(raw)

def freeze(source,prior,policy):
    raw=Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ZIP_SHA:raise ValueError("PIN_SOURCE_ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[n for n in z.namelist() if n.lower().endswith(".pgn")]
        if len(names)!=1 or z.testzip() is not None:raise ValueError("PIN_SOURCE_CRC")
        rows=list(game_records(z.read(names[0]).decode("latin-1")))
    old=prior["positions"]+policy["positions"]
    games={r["game_hash"] for r in old};fens={r["fen4"] for r in old}
    events={r["event"].strip().casefold() for r in old}
    candidates=[r for r in rows if r["game_hash"] not in games and r["fen4"] not in fens and r["event"].strip().casefold() not in events]
    selected=[];counts=collections.Counter();per_event=collections.Counter()
    for r in sorted(candidates,key=lambda r:(digest(SALT+r["game_hash"]),r["ordinal"])):
        if counts["scanned"]>=SCAN or len(selected)>=LIMIT:break
        event=r["event"].strip().casefold()
        if r["game_hash"] in games or r["fen4"] in fens or per_event[event]>=2:continue
        counts["scanned"]+=1
        b=chess.Board()
        for u in r["history"]:b.push_uci(u)
        if b.fen(en_passant="fen")!=r["fen"]:raise ValueError("PIN_HISTORY")
        pairs=contrasts(b);counts["eligible_pairs"]+=len(pairs)
        if not pairs:continue
        counts["roots_with_contrast"]+=1
        p=min(pairs,key=lambda p:(p["stratum"]!="exact_counts",digest(SALT+r["game_hash"]+p["pin"]+p["control"]+p["target"])))
        selected.append({**r,"contrast":p});counts[p["stratum"]]+=1
        per_event[event]+=1;games.add(r["game_hash"]);fens.add(r["fen4"])
    return {"schema":"c3x-pin-contrast-lock-v1","source_sha256":ZIP_SHA,"prior_sha256":PRIOR,
            "policy_sha256":POLICY,"selection_salt":SALT,"scan_cap":SCAN,"target_count":LIMIT,
            "engine_calls":0,"eligible_source_rows":len(candidates),"counts":dict(counts),
            "selected":len(selected),"event_headers":len(per_event),"positions":selected,
            "scope":"known prior event/game/FEN exclusions; same TWIC issue; natural contrast not causal intervention"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","prior","policy","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();r=freeze(a.source,load(a.prior,PRIOR),load(a.policy,POLICY))
    Path(a.output).write_text(json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
    print("PIN_CONTRAST_LOCK",json.dumps({k:v for k,v in r.items() if k!="positions"}),flush=True)
