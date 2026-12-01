"""Conservative first-reply goal envelopes for a fixed two-layer policy.

Each legal first reply gets equal counting weight, not each sampled leaf.
These are logical bounds under unconstrained unknown binary completions,
not probabilities, optimal-play values, or evidence of engine causality.
Terminal/ineligible branches are unresolved unless a comparable failure
already refutes the universal goal within that first reply.
"""
from fractions import Fraction


def first_reply_bounds(root, goal):
    total = root["first_total"]
    branches = root["first_replies"]
    if type(total) is not int or total < 0 or not 0 <= len(branches) <= total:
        raise ValueError("R69_FIRST_SUPPORT")
    if root["first_sampled"] != len(branches) or len({b["reply_uci"] for b in branches}) != len(branches):
        raise ValueError("R69_FIRST_IDENTITY")
    confirmed = refuted = 0
    for branch in branches:
        n, k = branch["second_total"], branch["second_sampled"]
        if type(n) is not int or type(k) is not int or not 0 <= k <= n:
            raise ValueError("R69_SECOND_SUPPORT")
        second = set()
        observations = []
        for path in branch["paths"]:
            trace = path["trace_uci"]
            if not 2 <= len(trace) <= 5 or trace[:2] != [root["uci"], branch["reply_uci"]]:
                raise ValueError("R69_PATH_IDENTITY")
            if len(trace) >= 4:
                if trace[3] in second:
                    raise ValueError("R69_DUPLICATE_SECOND_REPLY")
                second.add(trace[3])
            goals = path["goals"]
            if goals is not None:
                if len(trace) != 5 or path["terminal"] is not None or not isinstance(goals, list):
                    raise ValueError("R69_INELIGIBLE_GOAL")
                observations.append(goal in goals)
        if len(second) != k:
            raise ValueError("R69_SECOND_IDENTITY")
        if n == 0 and (len(branch["paths"]) != 1 or len(branch["paths"][0]["trace_uci"]) > 3):
            raise ValueError("R69_TERMINAL_STRUCTURE")
        if n > 0 and len(branch["paths"]) != k:
            raise ValueError("R69_PATH_COUNT")
        if False in observations:
            refuted += 1
        elif n > 0 and k == n and len(observations) == n:
            confirmed += 1
    return {"total": total, "confirmed": confirmed, "refuted": refuted,
            "unresolved": total-confirmed-refuted,
            "lower_numerator": confirmed if total else None,
            "upper_numerator": total-refuted if total else None}


def compare_bounds(a, b):
    if not a["total"] or not b["total"]:
        return {"direction": "INELIGIBLE", "gap_lower": None, "gap_upper": None}
    lo = Fraction(a["lower_numerator"], a["total"]) - Fraction(b["upper_numerator"], b["total"])
    hi = Fraction(a["upper_numerator"], a["total"]) - Fraction(b["lower_numerator"], b["total"])
    direction = "A" if lo > 0 else "B" if hi < 0 else "TIE" if lo == hi == 0 else "UNRESOLVED"
    return {"direction": direction, "gap_lower": [lo.numerator, lo.denominator],
            "gap_upper": [hi.numerator, hi.denominator]}
