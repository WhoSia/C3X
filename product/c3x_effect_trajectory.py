"""Replay-grounded directional effects, separated from intent and engine value.

Compare only equal turn-parity checkpoints. A persistent effect is observed
at the final two sampled checkpoints, not guaranteed beyond the horizon.
"""
import chess
from c3x_strategy_timeline import snapshot
from c3x_strategy_narrative import center

def measure(board, color):
    s = snapshot(board, color)
    out = {"material_balance": s["material"]}
    for i, side in enumerate((color, not color)):
        prefix = ("own", "opponent")[i] + "."
        out[prefix+"center_attacks"] = len(center(board, side))
        out[prefix+"passed_pawns"] = len(s["passed_pawns"][i])
        out[prefix+"absolute_pins"] = len(s["pins"][i])
        out[prefix+"open_file_rooks"] = len(s["open_rooks"][i])
        # Geometric destination count; pinned pieces and unsafe destinations
        # remain included. Captures/development can both change this count.
        own = board.occupied_co[side]
        out[prefix+"nonpawn_destinations"] = sum(
            len(board.attacks(sq) & ~chess.SquareSet(own))
            for pt in (chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN)
            for sq in board.pieces(pt,side))
        king = board.king(side)
        if king is None:
            raise ValueError("EFFECT_MISSING_KING")
        out[prefix+"king_centrality"] = min(
            max(abs(chess.square_file(king)-chess.square_file(t)),
                abs(chess.square_rank(king)-chess.square_rank(t)))
            for t in (chess.D4,chess.E4,chess.D5,chess.E5))
    return out

def direction(delta, metric):
    threshold = 3 if metric.endswith("nonpawn_destinations") else 100 if metric=="material_balance" else 1
    return 1 if delta >= threshold else -1 if delta <= -threshold else 0

def trajectory(board, uci, horizon=8):
    if type(horizon) is not int or horizon < 4 or horizon % 2:
        raise ValueError("EFFECT_HORIZON")
    b = board.copy(stack=True)
    color = b.turn
    baseline = measure(b,color)
    checkpoints = [{"ply":0,"values":baseline}]
    for i,u in enumerate(uci[:horizon],1):
        m = chess.Move.from_uci(u)
        if b.is_game_over(claim_draw=False) or m not in b.legal_moves:
            raise ValueError("EFFECT_ILLEGAL_LINE")
        b.push(m)
        if i % 2 == 0:
            checkpoints.append({"ply":i,"values":measure(b,color)})
    complete = len(uci)>=horizon
    effects=[]
    for metric,value in baseline.items():
        ds=[direction(c["values"][metric]-value,metric) for c in checkpoints[1:]]
        for sign in (-1,1):
            where=[c["ply"] for c,d in zip(checkpoints[1:],ds) if d==sign]
            if not where:continue
            end=bool(ds and ds[-1]==sign)
            sustained=complete and len(ds)>=2 and ds[-2:]==[sign,sign]
            effects.append({"metric":metric,"direction":sign,"first_ply":where[0],
                            "observed_plies":where,"end_present":end,
                            "final_two_observed":sustained,
                            "returned_or_reversed":any(d!=sign for d in ds[ds.index(sign)+1:])})
    return {"horizon":horizon,"complete":complete,"checkpoints":checkpoints,"effects":effects}

def recurring_effects(paths):
    """Count per distinct first reply, no weighting or causal inference."""
    if len({p["reply"] for p in paths})!=len(paths):
        raise ValueError("EFFECT_DUPLICATE_REPLY")
    full=[p for p in paths if p["trajectory"]["complete"]]
    counts={}
    for p in full:
        for e in p["trajectory"]["effects"]:
            if e["final_two_observed"]:
                key=(e["metric"],e["direction"])
                counts.setdefault(key,[]).append({"reply":p["reply"],"first_ply":e["first_ply"]})
    return {"sampled":len(paths),"complete":len(full),
            "recurring":[{"metric":m,"direction":d,"support":len(v),"witnesses":v}
                         for (m,d),v in sorted(counts.items()) if len(v)>=2]}
