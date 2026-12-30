"""Does "needed now" imply "needed at all" in a two-outcome game?

Exact computation, written after a proof (2026-12-24, Claude); no engine, no
hypothesis test. Target: Search and planning. Learner sentence: "because of
...Nb6" can be true although ...Nb6 may also come a move later.

Random finite two-outcome games with cycles. White wants to reach a won node;
every other play is not a win. Two moves A and B of the mover, A good and B bad.
A label is struck out either once, where the line plays it (LOCAL reason), or
everywhere (PERSISTENT reason). It is a reason if A and B then have the same
result.
Claim (two-outcome games only): if striking out never takes a side's last move,
LOCAL implies PERSISTENT; the converse fails. Without that condition the claim
must fail too (control). The two-outcome qualifier is load-bearing: a 2026-12-30
boundary probe (DSP-088 K-4) found counterexamples at three outcome values (68
of 28,101 cases) and four (81 of 31,264), none at two (21,226 cases). This
script's own 600,000-game run gives 5,164 cases: 1,040 local, all persistent,
399 persistent and not local, gap > 0 in exactly the 1,040 local cases. Do not
read the claim over many-valued (centipawn) values.
"""
import random
import sys
from collections import Counter


def solve(succ, white, won, ban=None):
    """Nodes from which White forces a won node."""
    out, more = set(won), True
    while more:
        more = False
        for v, moves in enumerate(succ):
            to = [t for t, label in moves if label != ban]
            if v not in out and to and (any if white[v] else all)(t in out for t in to):
                out.add(v)
                more = True
    return out


def trial(rng, strip):
    """(kind, local, persistent) of one random two-outcome game, or None if it does not apply."""
    n = rng.randint(4, 12)
    white = [rng.random() < .5 for _ in range(n)]
    ends = set(rng.sample(range(n), rng.randint(1, max(1, n // 3))))
    won = [v for v in ends if rng.random() < .6]
    succ = [[] if v in ends else [(rng.randrange(n), (white[v], rng.randrange(4))) for _ in range(rng.randint(1, 4))] for v in range(n)]
    full = solve(succ, white, won)
    a, b = rng.sample(range(n), 2)
    mover = rng.random() < .5
    good = lambda v, wins: (v in wins) == mover
    if mover in (white[a], white[b]) or not good(a, full) or good(b, full):
        return None
    kind, node = rng.choice(("REPLY", "FOLLOW_UP")), b
    if kind == "FOLLOW_UP":
        if not succ[a]:
            return None
        node = rng.choice(succ[a])[0]
        if white[node] != mover:
            return None
    if not succ[node]:
        return None
    label = rng.choice(succ[node])[1]
    left = [good(t, full) for t, other in succ[node] if other != label]
    if not left or not strip and any(moves and all(x == label for _, x in moves) for moves in succ):
        return None
    ban = solve(succ, white, won, label)
    return kind, all(left) if kind == "REPLY" else not any(left), good(a, ban) == good(b, ban)


def run(games, strip, seed=1):
    rng = random.Random(seed)
    return Counter(x for x in (trial(rng, strip) for _ in range(games)) if x)


if __name__ == "__main__":
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 600000
    for strip in (False, True):
        c = run(games, strip)
        pick = lambda local, persistent: sum(k for (_, l, p), k in c.items() if (l, p) == (local, persistent))
        print("last move may be taken" if strip else "last move is kept", {"cases": sum(c.values()), "local": pick(True, True) + pick(True, False),
              "local_not_persistent": pick(True, False), "persistent_not_local": pick(False, True)})
