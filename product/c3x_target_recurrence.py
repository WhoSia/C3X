"""Observed cross-reply target recurrence, not a causal or intent claim."""

def recurring_targets(replies):
    """Return targets newly attacked by our side in every sampled reply line.

    Distinct first replies are required. Retain one deterministic witness per
    branch and target, including the exact UCI and timing. A matching square
    and piece type is NOT proof of identical piece identity or strategic intent.
    """
    if len(replies) < 2 or len({r["reply_uci"] for r in replies}) != len(replies):
        return []
    maps = []
    for r in replies:
        witnesses = {}
        for step in r["line"]["targets"]:
            if step["actor"] != "own" or step["ply"] < 3:
                continue
            for target in step["targets"]:
                key = (target["square"], target["piece"])
                entry = {
                    "reply": r["reply"], "reply_uci": r["reply_uci"],
                    "uci": step["uci"], "san": step["san"], "ply": step["ply"],
                    "target_moves_next": target["next_reply_moves_target"],
                }
                witnesses.setdefault(key, []).append(entry)
        maps.append(witnesses)
    result = []
    for square, piece in sorted(set.intersection(*(set(m) for m in maps))):
        groups = [m[(square, piece)] for m in maps]
        # Prefer demonstrating recurrence across different moves only when no
        # single concrete action is present in all branches.
        common_actions = set.intersection(*({w["uci"] for w in g} for g in groups))
        if common_actions:
            continue
        observed = [min(g, key=lambda w: (not w["target_moves_next"], w["ply"], w["uci"])) for g in groups]
        result.append({"square": square, "piece": piece, "observed": observed,
                       "scope": "sampled_geometric_target_recurrence"})
    return sorted(result, key=lambda p: (-sum(w["target_moves_next"] for w in p["observed"]),
                                        max(w["ply"] for w in p["observed"]), p["square"], p["piece"]))
