"""Outcome-blind support census for pin/mobility contrasts.

Same issue as prior exposed cohorts; no new corpus independence claim.
Predeclared minimum eight distinct games per edge, at most two per event,
one pair per root/edge. No outcome-based fallback or threshold change.
"""
import argparse,collections,hashlib,io,json,zipfile
from pathlib import Path
import chess
from c3x_pin_contrast_cohort import load,PRIOR,POLICY,ZIP_SHA
from c3x_specificity_cohort import game_records,digest
from c3x_pin_mobility_cells import EDGES,candidate_pairs

PIN="82e1f9db9b69bd2c2dc088fa8570e32d0c25edc99c7b88fb30a4e69730a1ba63"
SALT="C40|pin-mobility-cells|20261207|"
SCAN=600
MINIMUM=8
CAP=32

def run(a):
    raw=Path(a.source).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ZIP_SHA:raise ValueError("CELL_SOURCE")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[n for n in z.namelist() if n.lower().endswith(".pgn")]
        if len(names)!=1 or z.testzip() is not None:raise ValueError("CELL_ZIP")
        rows=list(game_records(z.read(names[0]).decode("latin-1")))
    old=load(a.prior,PRIOR)["positions"]+load(a.policy,POLICY)["positions"]+load(a.pin,PIN)["positions"]
    events={r["event"].strip().casefold() for r in old};games={r["game_hash"] for r in old};fens={r["fen4"] for r in old}
    selected={ "/".join(e):[] for e in EDGES};counts=collections.Counter();events_per=collections.defaultdict(collections.Counter)
    seen=set();seen_fens=set()
    for r in sorted(rows,key=lambda r:(digest(SALT+r["game_hash"]),r["ordinal"])):
        ev=r["event"].strip().casefold();key=r["game_hash"];fen=r["fen4"]
        if ev in events or key in games or key in seen or fen in fens or fen in seen_fens:continue
        if counts["scanned"]>=SCAN:break
        counts["scanned"]+=1;seen.add(key);seen_fens.add(fen)
        b=chess.Board()
        for u in r["history"]:b.push_uci(u)
        if b.fen(en_passant="fen")!=r["fen"]:raise ValueError("CELL_FEN")
        pairs=candidate_pairs(b)
        for e in selected:
            eligible=[p for p in pairs if p["edge"]==e]
            counts[e+"_pairs"]+=len(eligible);counts[e+"_roots"]+=bool(eligible)
            if not eligible or len(selected[e])>=CAP or events_per[e][ev]>=2:continue
            p=min(eligible,key=lambda p:(p["stratum"]!="exact_sets",digest(SALT+key+p["a"]+p["b"]+p["target"])))
            selected[e].append({**r,"contrast":p});events_per[e][ev]+=1
    support={e:{"selected":len(rs),"events":len(events_per[e]),"exact_sets":sum(r["contrast"]["stratum"]=="exact_sets" for r in rs),
                "status":"SUPPORTED_FOR_PILOT" if len(rs)>=MINIMUM else "HOLD_SUPPORT"} for e,rs in selected.items()}
    result={"schema":"c3x-pin-mobility-support-v1","source_sha":ZIP_SHA,"excluded_locks":[PRIOR,POLICY,PIN],
            "counts":dict(counts),"support":support,"selected":selected,"minimum_per_edge":MINIMUM,"engine_calls":0,
            "scope":"same issue; matched natural edge contrasts, not a crossed randomized factorial; no engine outputs; edge-wise support may structurally fail"}
    Path(a.output).write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("PIN_MOBILITY_SUPPORT",json.dumps({k:v for k,v in result.items() if k!="selected"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","prior","policy","pin","output"):p.add_argument("--"+k,required=True)
    run(p.parse_args())
