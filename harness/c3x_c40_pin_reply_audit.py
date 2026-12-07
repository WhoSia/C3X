"""Outcome-free reply-set audit on exact locked seven-root pilot."""
import argparse,collections,json
from pathlib import Path
import chess
from c3x_pin_contrast_cohort import load
from c3x_pin_reply_identity import reply_identity

LOCK="82e1f9db9b69bd2c2dc088fa8570e32d0c25edc99c7b88fb30a4e69730a1ba63"
def run(path):
    lock=load(path,LOCK);rows=[];counts=collections.Counter()
    for r in lock["positions"]:
        b=chess.Board()
        for u in r["history"]:b.push_uci(u)
        p=r["contrast"];v=reply_identity(b,p["pin"],p["control"],p["target"])
        if len(v["target_moves_lost"])!=p["target_legal_loss"] or abs(v["other_count_delta"])!=p["other_legal_delta"]:
            raise ValueError("PIN_REPLY_LOCK_PARITY")
        counts["exact_count_roots"]+=v["other_count_delta"]==0
        counts["exact_set_roots"]+=v["other_symmetric_difference"]==0
        counts["release_roots"]+=bool(v["pin_released_after_reply"])
        counts["retention_roots"]+=bool(v["pin_retained_after_reply"])
        counts["target_moves_lost"]+=len(v["target_moves_lost"])
        counts["other_moves_lost"]+=len(v["other_moves_lost"])
        counts["other_moves_gained"]+=len(v["other_moves_gained"])
        counts["release_replies"]+=len(v["pin_released_after_reply"])
        counts["retention_replies"]+=len(v["pin_retained_after_reply"])
        rows.append({"case":r["game_hash"],"stratum":p["stratum"],**v})
    return {"summary":{"roots":len(rows),**counts},"records":rows,"engine_calls":0,"lock_sha":LOCK,
            "scope":"same exposed pilot, exact legal reply sets; no outcome-based filtering or causal pin claim"}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("lock");p.add_argument("output");a=p.parse_args()
    r=run(a.lock);Path(a.output).write_text(json.dumps(r,indent=2)+"\n")
    print("PIN_REPLY_IDENTITY",json.dumps(r["summary"]),flush=True)
