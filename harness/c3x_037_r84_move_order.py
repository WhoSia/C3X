"""R84 exact legal move-order reconvergence, no search evaluation."""
import argparse,collections
from pathlib import Path
import chess
from c3x_037_r82c_native import SOURCE,sha,write
from c3x_037_r83_readout import load,require
from c3x_034_r72_candidate_admission import board_from

def branch(b,u,r,v):
    p=b.copy(stack=True);path=[]
    for x in (u,r,v):
        if p.is_game_over(claim_draw=False):return None,"TERMINAL_BEFORE_NEXT"
        m=chess.Move.from_uci(x)
        if m not in p.legal_moves:return None,"ILLEGAL_NEXT"
        path.append(p.san(m));p.push(m)
    return {"uci":[u,r,v],"san":path,"fen":p.fen(),"claim_draw":p.can_claim_draw(),
            "repetition":p.is_repetition(3),"terminal":p.is_game_over(claim_draw=False)},"OK"

def replies(b,u):
    p=b.copy(stack=True);p.push_uci(u)
    return set() if p.is_game_over(claim_draw=False) else {m.uci() for m in p.legal_moves}

def contrast(b,pair):
    require(len(pair)==2 and len(set(pair))==2 and all(chess.Move.from_uci(u) in b.legal_moves for u in pair),"root pair")
    a,c=pair;ra,rb=replies(b,a),replies(b,c);common=sorted(ra&rb);rows=[]
    for r in common:
        x,sx=branch(b,a,r,c);y,sy=branch(b,c,r,a)
        four=bool(x and y and x["fen"].split()[:4]==y["fen"].split()[:4])
        full=bool(x and y and x["fen"]==y["fen"])
        equal_status=bool(x and y and all(x[k]==y[k] for k in ("claim_draw","repetition","terminal")))
        rows.append({"reply":r,"status":[sx,sy],"paths":[x,y],"fen4_equal":four,"full_fen_equal":full,"draw_terminal_status_equal":equal_status})
    return {"pair":pair,"reply_counts":[len(ra),len(rb)],"only_a":sorted(ra-rb),"only_b":sorted(rb-ra),
            "common":rows,"reconvergence_count":sum(x["fen4_equal"] for x in rows),
            "full_fen_count":sum(x["full_fen_equal"] for x in rows)}

def summarize(rows):
    return {"n":len(rows),"any_reconvergence":sum(r["contrast"]["reconvergence_count"]>0 for r in rows),
            "any_full_fen":sum(r["contrast"]["full_fen_count"]>0 for r in rows),
            "asymmetric_reply_sets":sum(bool(r["contrast"]["only_a"] or r["contrast"]["only_b"]) for r in rows),
            "both":sum(bool(r["contrast"]["reconvergence_count"] and (r["contrast"]["only_a"] or r["contrast"]["only_b"])) for r in rows),
            "common_reply_count":sum(len(r["contrast"]["common"]) for r in rows),
            "reconvergence_witnesses":sum(r["contrast"]["reconvergence_count"] for r in rows),
            "full_fen_witnesses":sum(r["contrast"]["full_fen_count"] for r in rows),
            "equal_draw_terminal_status_witnesses":sum(c["fen4_equal"] and c["draw_terminal_status_equal"] for r in rows for c in r["contrast"]["common"]),
            "status_counts":dict(collections.Counter("/".join(c["status"]) for r in rows for c in r["contrast"]["common"]))}
def run(source,candidate,expected_candidate,out):
    s=load(source,SOURCE);c=load(candidate,expected_candidate)
    require(s["status"]=="FROZEN" and s["engine_queries"]==0 and c["source_sha"]==SOURCE and c["activation_seen"] is False and c["judge_seen"] is False,"freeze identity")
    require(len(s["positions"])==len(c["rows"])==192,"scope")
    rows=[]
    for a,r in zip(s["positions"],c["rows"],strict=True):
        require(all(a[k]==r[k] for k in ("game_sha256","root_fen","moves_before_uci","group","split")),"source row")
        b=board_from(a);require(not b.turn,"black root")
        rows.append({"case":a["game_sha256"],"group":a["group"],"stable":r["stable"],"contrast":contrast(b,r["pair"])})
    result={"schema":"c3x-r84-legal-move-order-v1","source_sha":SOURCE,"candidate_sha":expected_candidate,
            "scope":"legal three-ply same-reply reachability; not strategy equivalence, minimax or choice",
            "engine_queries":0,"all":summarize(rows),"stable":summarize([r for r in rows if r["stable"]]),"records":rows}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);digest=write(p,result)
    print("R84_RESULT",digest,__import__("json").dumps({k:v for k,v in result.items() if k!="records"},sort_keys=True),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","candidate","expected_candidate","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.candidate,a.expected_candidate,a.out)
