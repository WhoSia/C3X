"""Frozen prospective policy comparison on a fixed completed-game cohort.

The cohort is a small historical-game diagnostic, not a claim of unseen
training data. Candidate/plan eligibility is decided from the initial search
only, never the deep reference sweep. All non-eligible roots are reported.
"""
import argparse
import json
from pathlib import Path
import chess
import chess.engine
from c3x_analysis_application import NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_assistant import search, line
from c3x_focused_probe import execute_probe
from c3x_reply_selection import rank_replies
from c3x_plan_audit import audit, uniform_detection_probability

# Complete historical games, fixed SAN prefixes at designated plies.
# Morphy is already exposed in browser tests; remaining games are not
# certified independent of earlier project work. No claim of held-out data.
GAMES = {
    "opera": "e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5 Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#",
    "immortal": "e4 e5 f4 exf4 Bc4 Qh4+ Kf1 b5 Bxb5 Nf6 Nf3 Qh6 d3 Nh5 Nh4 Qg5 Nf5 c6 g4 Nf6 Rg1 cxb5 h4 Qg6 h5 Qg5 Qf3 Ng8 Bxf4 Qf6 Nc3 Bc5 Nd5 Qxb2 Bd6 Bxg1 e5 Qxa1+ Ke2 Na6 Nxg7+ Kd8 Qf6+ Nxf6 Be7#",
    "evergreen": "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O d3 Qb3 Qf6 e5 Qg6 Re1 Nge7 Ba3 b5 Qxb5 Rb8 Qa4 Bb6 Nbd2 Bb7 Ne4 Qf5 Bxd3 Qh5 Nf6+ gxf6 exf6 Rg8 Rad1 Qxf3 Rxe7+ Nxe7 Qxd7+ Kxd7 Bf5+ Ke8 Bd7+ Kf8 Bxe7#",
}
PLIES = (12, 16, 20, 24)
NODES = 40000
SCREEN = 20000
K = 3
HORIZON = 8
MARGIN = 30
PIECES = {"폰":chess.PAWN,"나이트":chess.KNIGHT,"비숍":chess.BISHOP,"룩":chess.ROOK,"퀸":chess.QUEEN}

def cohort():
    for name, game in GAMES.items():
        b = chess.Board()
        positions = {}
        for i, san in enumerate(game.split(),1):
            b.push_san(san)
            if i in PLIES:
                positions[i] = b.copy(stack=True)
        if not b.is_game_over(claim_draw=False):
            raise ValueError("COHORT_NOT_COMPLETED")
        for i in PLIES:
            yield name, i, positions[i]

def witness_keys(l):
    return {(x["uci"],t["square"],t["piece"])
            for x in l["targets"] if x["actor"]=="own" and x["ply"]>=3
            for t in x["targets"] if t["piece"] in PIECES}

def evaluate(board, engine):
    roots, n = search(engine, board, NODES)
    candidate = roots[0]["uci"]
    m = chess.Move.from_uci(candidate)
    child = board.copy(stack=True)
    child.push(m)
    record = {"fen":board.fen(en_passant="fen"),"candidate":candidate,
              "history":[m.uci() for m in board.move_stack],"reported_nodes":n,"calls":1}
    if child.is_game_over(claim_draw=False):
        return {**record,"eligible":False,"reason":"terminal"}
    top, n = search(engine, child, SCREEN, 3)
    record["reported_nodes"] += n
    record["calls"] += 1
    # Use only the initial screened paths to propose a concrete plan.
    lines = [line(board,[candidate]+r["pv"],HORIZON) for r in top]
    keys = set.intersection(*(witness_keys(l) for l in lines))
    if len(lines)<2 or not keys:
        return {**record,"eligible":False,"reason":"no_shared_plan_in_screen"}
    action, square, piece = min(keys)
    legal = sorted(m.uci() for m in child.legal_moves)
    sampled = [r["uci"] for r in top]
    pool = [u for u in legal if u not in sampled]
    if not pool:
        return {**record,"eligible":False,"reason":"no_unseen_replies"}
    k=min(K,len(pool))
    ranked=rank_replies(board,candidate,action,square,PIECES[piece],sampled)
    structural=[r["reply"] for r in ranked[:k]]
    # Engine-ranked baseline: one new MultiPV call, same screening budget,
    # constrained to the remaining pool. Uses an extra SCREEN requested nodes,
    # explicitly accounted for rather than claiming strict cost matching.
    infos=engine.analyse(child,chess.engine.Limit(nodes=SCREEN),
                          multipv=k,root_moves=[chess.Move.from_uci(u) for u in pool],
                          game=object(),info=chess.engine.INFO_ALL)
    if isinstance(infos,dict):infos=[infos]
    engine_rank=[r["pv"][0].uci() for r in infos]
    assert len(engine_rank)==k and len(set(engine_rank))==k and set(engine_rank)<=set(pool)
    screen_nodes=max(r.get("nodes",0) for r in infos)
    # Reference acquisition is separate from both policies.
    probes=[execute_probe(board,child,m,chess.Move.from_uci(u),NODES,engine) for u in legal]
    truth=audit(probes,legal,action=action,square=square,piece=piece,horizon=HORIZON,margin_cp=MARGIN)
    marked={r["reply"] for r in truth["competitive_full_nonwitness"]} & set(pool)
    all_non={r["reply"] for r in truth["rows"] if r["state"]=="NOT_OBSERVED_FULL"} & set(pool)
    return {**record,"eligible":True,"plan":[action,square,piece],"initial":sampled,
            "pool":len(pool),"k":k,"structural":structural,"engine_rank":engine_rank,
            "competitive_nonwitness_pool":len(marked),
            "structural_hits":len(marked&set(structural)),"engine_hits":len(marked&set(engine_rank)),
            "structural_any_nonwitness":len(all_non&set(structural)),
            "engine_any_nonwitness":len(all_non&set(engine_rank)),
            "random_detection_probability":uniform_detection_probability(len(pool),len(marked),k),
            "structural_requested_nodes":k*NODES,"engine_requested_nodes":SCREEN+k*NODES,
            "engine_screen_reported_nodes":screen_nodes,
            "reference_calls":len(probes),"reference_reported_nodes":sum(p["reported_nodes"] for p in probes),
            "audit":truth,"probes":probes,"rank_features":ranked}

def run(args):
    sessions=NativeEngineSessions(args.stockfish,evaluation_profile("nnue",args.nnue))
    results=[]
    with sessions.session() as (engine,provenance):
        for game,ply,b in cohort():
            r=evaluate(b,engine)
            r.update(game=game,ply=ply)
            results.append(r)
            print("POLICY_CASE",json.dumps({k:v for k,v in r.items() if k not in ("audit","probes","rank_features","history")},ensure_ascii=False),flush=True)
    eligible=[r for r in results if r["eligible"]]
    summary={"roots":len(results),"eligible":len(eligible),
             "structural_detected":sum(r["structural_hits"]>0 for r in eligible),
             "engine_detected":sum(r["engine_hits"]>0 for r in eligible),
             "uniform_expected_detected":sum(r["random_detection_probability"] for r in eligible),
             "reference_calls":sum(r["reference_calls"] for r in eligible),
             "reference_reported_nodes":sum(r["reference_reported_nodes"] for r in eligible)}
    Path(args.output).write_text(json.dumps({"summary":summary,"provenance":provenance,"cases":results},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("POLICY_SUMMARY",json.dumps(summary),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stockfish",required=True)
    p.add_argument("--nnue",required=True)
    p.add_argument("--output",default="reply-selection-receipt.json")
    run(p.parse_args())
