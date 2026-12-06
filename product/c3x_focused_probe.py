"""One explicitly chosen candidate/reply probe, using the existing UCI and replay core."""
import json
import chess
from c3x_request_contracts import assistant_request
from c3x_assistant import search, line

def probe_request(raw):
    if not isinstance(raw, bytes) or len(raw) > 32768:
        raise ValueError("PROBE_REQUEST_SIZE")
    data = json.loads(raw.decode("utf-8"))
    required = {"fen", "candidate", "reply"}
    if not isinstance(data, dict) or not required.issubset(data) or set(data) - (required | {"history", "nodes"}):
        raise ValueError("PROBE_REQUEST_FIELDS")
    if not all(isinstance(data[k], str) and len(data[k]) in (4, 5) for k in ("candidate", "reply")):
        raise ValueError("PROBE_MOVE")
    req = {k: v for k, v in data.items() if k in ("fen", "history", "nodes")}
    req["manual"] = data["candidate"]
    req, board = assistant_request(json.dumps(req).encode())
    candidate = chess.Move.from_uci(data["candidate"])
    child = board.copy(stack=True)
    child.push(candidate)
    reply = chess.Move.from_uci(data["reply"])
    if child.is_game_over(claim_draw=False) or reply not in child.legal_moves:
        raise ValueError("PROBE_ILLEGAL_REPLY")
    return req, board, child, candidate, reply

def root_score(row):
    """Convert the forced reply search from opponent POV to root mover POV."""
    return {"cp": None if row["cp"] is None else -row["cp"],
            "mate": None if row["mate"] is None else -row["mate"],
            "bound": {"lower": "upper", "upper": "lower", "none": "none", "both": "both"}[row["bound"]],
            "depth": row["depth"]}

def execute_probe(board, child, candidate, reply, nodes, engine):
    rows, reported = search(engine, child, nodes, forced=reply)
    row = rows[0]
    evidence = line(board, [candidate.uci()] + row["pv"], 8)
    return {"schema": "c3x-reply-probe-v1",
            "fen": board.fen(en_passant="fen"),
            "candidate": candidate.uci(), "candidate_san": board.san(candidate),
            "reply": reply.uci(), "reply_san": child.san(reply),
            "forced_reply_score": root_score(row),
            "nodes_requested": nodes, "reported_nodes": reported, "engine_calls": 1,
            "legal_replies": child.legal_moves.count(), "sampled_replies": 1,
            "line": {k: v for k, v in evidence.items() if k != "frames"},
            "scope": {"score_pov": "root_side_to_move",
                      "search_position": "after_candidate",
                      "only_selected_reply": True,
                      "causal_explanation_validated": False,
                      "requested_nodes_are_not_hard_cap": True}}
