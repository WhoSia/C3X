"""Finite-horizon plan witness audit over a fully enumerated first-reply set.

This is not a plan verifier: a missing witness on a PV is not a proof that
the plan is impossible. Short PVs are reported separately as censored.
"""
from math import comb

def has_witness(probe, action, square, piece):
    return any(step["actor"] == "own" and step["ply"] >= 3
               and (action is None or step["uci"] == action)
               and any(t["square"] == square and t["piece"] == piece
                       for t in step["targets"])
               for step in probe["line"]["targets"])

def audit(probes, legal_replies, *, action, square, piece, horizon=8, margin_cp=30):
    expected = set(legal_replies)
    actual = [p["reply"] for p in probes]
    if not expected or len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError("PLAN_AUDIT_REPLY_COVERAGE")
    if type(horizon) is not int or horizon < 3 or type(margin_cp) is not int or margin_cp < 0:
        raise ValueError("PLAN_AUDIT_SETTINGS")
    # This audit consumes already replayed, same-position, same-budget receipts.
    identities = {(p["fen"], p["candidate"], p["nodes_requested"],
                   p["scope"]["score_pov"]) for p in probes}
    if len(identities) != 1 or next(iter(identities))[3] != "root_side_to_move":
        raise ValueError("PLAN_AUDIT_CONTEXT")
    rows = []
    for p in probes:
        if len(p["line"]["uci"]) > horizon:
            raise ValueError("PLAN_AUDIT_HORIZON")
        hit = has_witness(p, action, square, piece)
        full = len(p["line"]["uci"]) == horizon
        sc = p["forced_reply_score"]
        rows.append({"reply": p["reply"], "san": p["reply_san"],
                     "state": "OBSERVED" if hit else "NOT_OBSERVED_FULL" if full else "NOT_OBSERVED_SHORT",
                     "cp": sc["cp"] if sc["bound"] == "none" and sc["mate"] is None else None})
    exact = [r["cp"] for r in rows if r["cp"] is not None]
    min_cp = min(exact) if exact else None
    competitive = [r for r in rows if min_cp is not None and r["cp"] is not None and r["cp"] <= min_cp + margin_cp]
    return {"total": len(rows), "observed": sum(r["state"] == "OBSERVED" for r in rows),
            "not_observed_full": sum(r["state"] == "NOT_OBSERVED_FULL" for r in rows),
            "not_observed_short": sum(r["state"] == "NOT_OBSERVED_SHORT" for r in rows),
            "minimum_unbounded_cp": min_cp, "margin_cp": margin_cp,
            "competitive_cp_count": len(competitive),
            "competitive_full_nonwitness": [r for r in competitive if r["state"] == "NOT_OBSERVED_FULL"],
            "rows": rows,
            "scope": "finite sampled continuations; unbounded UCI scores are not game-theoretic values"}

def uniform_detection_probability(total, detectable, k):
    """Exact finite-set probability of drawing >=1 marked reply without replacement."""
    if not all(type(x) is int for x in (total, detectable, k)) or not 0 <= detectable <= total or not 0 <= k <= total:
        raise ValueError("PLAN_AUDIT_SAMPLE")
    return 1 - comb(total - detectable, k) / comb(total, k)
