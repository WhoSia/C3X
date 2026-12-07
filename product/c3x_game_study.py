"""Bounded whole-game study using the same focused explainer as MCP.

Scout all plies, then explain a few selected alternative moves. A scout
is not a referee. Mixed-depth finite reports never produce a CP gap.
"""
import json
import chess
from c3x_pgn_import import parse_pgn_text
from c3x_assistant import search
from c3x_focused_comparison import compare_moves
from c3x_game_coaching import coaching
from c3x_request_contracts import MAX_PGN_REQUEST_BYTES

SCAN_NODES=10000
DETAIL_NODES=40000
MAX_PLIES=200
MAX_LESSONS=6

def study_request(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_PGN_REQUEST_BYTES:raise ValueError("STUDY_SIZE")
    d=json.loads(raw.decode("utf-8"))
    if not isinstance(d,dict) or "pgn" not in d or set(d)-{"pgn","side","max_lessons"}:raise ValueError("STUDY_FIELDS")
    side=d.get("side","both");limit=d.get("max_lessons",3)
    if side not in ("white","black","both") or type(limit) is not int or not 1<=limit<=MAX_LESSONS:
        raise ValueError("STUDY_SETTINGS")
    game=parse_pgn_text(d["pgn"])
    if game["result"] not in ("1-0","0-1","1/2-1/2"):raise ValueError("STUDY_COMPLETED_GAME_REQUIRED")
    if game["ply_count"]>MAX_PLIES:raise ValueError("STUDY_PLY_CAP")
    return game,side,limit

def comparable_gap(a,b):
    if any(x["bound"]!="none" or x["mate"] is not None or type(x["cp"]) is not int or type(x["depth"]) is not int for x in (a,b)) or a["depth"]!=b["depth"]:return None
    return b["cp"]-a["cp"]

def select_lessons(rows,limit):
    eligible=[r for r in rows if r["status"]=="ALTERNATIVE_OBSERVED"]
    # Large comparable positive gaps first, then quiet alternatives, then
    # unresolved comparisons. Never call an unresolved candidate a mistake.
    ranked=sorted(eligible,key=lambda r:(0 if r["gap_cp"] is not None and r["gap_cp"]>=30 else 1 if r["quiet"] else 2,
        -(r["gap_cp"] or 0),r["ply"]))
    return sorted(ranked[:limit],key=lambda r:r["ply"])

def study_game(game,side,limit,engine):
    board=chess.Board();rows=[];calls=reported=requested=0
    def query(b,forced=None):
        nonlocal calls,reported,requested
        rr,n=search(engine,b,SCAN_NODES,forced=forced)
        calls+=1;reported+=n;requested+=SCAN_NODES
        return rr[0]
    for pos in game["positions"]:
        u=pos["played_uci"];m=chess.Move.from_uci(u)
        if board.fen(en_passant="fen")!=pos["fen_before"] or [x.uci() for x in board.move_stack]!=pos["history_uci"] or m not in board.legal_moves:
            raise ValueError("STUDY_HISTORY")
        row={k:pos[k] for k in ("ply","display_label","side_to_move","played_uci","played_san","fen_before")}
        row.update({"gap_cp":None,"quiet":not(board.is_capture(m) or board.gives_check(m) or board.is_castling(m) or m.promotion)})
        if side not in ("both",pos["side_to_move"]):row["status"]="SIDE_NOT_SELECTED"
        elif board.legal_moves.count()==1:row["status"]="ONLY_LEGAL_MOVE"
        else:
            scout=query(board);row["scout"]=scout
            if scout["uci"]==u:row["status"]="SCOUT_AGREES"
            else:
                a=query(board,m);b=query(board,chess.Move.from_uci(scout["uci"]))
                row.update({"status":"ALTERNATIVE_OBSERVED","alternative_uci":b["uci"],"alternative_san":b["san"],
                            "played_score":{k:a[k] for k in ("cp","mate","bound","depth")},
                            "alternative_score":{k:b[k] for k in ("cp","mate","bound","depth")},
                            "gap_cp":comparable_gap(a,b)})
        rows.append(row);board.push(m)
    lessons=[]
    for row in select_lessons(rows,limit):
        pos=game["positions"][row["ply"]-1];b=chess.Board()
        for u in pos["history_uci"]:b.push_uci(u)
        d=compare_moves(b,[row["played_uci"],row["alternative_uci"]],engine,DETAIL_NODES)
        calls+=d["engine_calls"];reported+=d["reported_nodes"];requested+=d["requested_ceiling"]
        lessons.append({"ply":row["ply"],"label":row["display_label"],"fen":pos["fen_before"],"history":pos["history_uci"],
                        "selection":"COMPARABLE_POSITIVE_SCAN_GAP" if row["gap_cp"] is not None and row["gap_cp"]>=30 else "OBSERVED_ALTERNATIVE",
                        "scan_gap_cp":row["gap_cp"],"detail_alternative_minus_played_cp":None if d["gap_cp"] is None else -d["gap_cp"],"detail":d})
    return {"schema":"c3x-game-study-v1","headers":game["headers"],"side":side,"timeline":rows,"lessons":lessons,"coaching":coaching(lessons),
            "summary":{"plies":len(rows),"selected_side_plies":sum(r["status"]!="SIDE_NOT_SELECTED" for r in rows),
                       "alternatives":sum(r["status"]=="ALTERNATIVE_OBSERVED" for r in rows),
                       "comparable_pairs":sum(r["gap_cp"] is not None for r in rows),"lessons":len(lessons)},
            "engine_calls":calls,"reported_nodes":reported,"requested_ceiling":requested,
            "scope":{"completed_pgn_declared_result":True,"scout_nodes":SCAN_NODES,"detail_nodes":DETAIL_NODES,
                     "gap_pov":"alternative_minus_played_root_mover_cp","detail_raw_gap_pov":"played_minus_alternative_root_mover_cp",
                     "all_legal_moves_scored":False,"independent_referee":False,"learner_transfer_validated":False}}
