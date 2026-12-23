import contextlib
import unittest
from unittest import mock

import chess

import c3x_move_strength as W
import c3x_reason_check as R
import why_strong as Y

# After 3...f6 White answers d4; the pass before it lets Black play d5.
FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
WORSE = ["f7f6", "d2d4", "e5d4", "f3d4", "c6d4", "d1d4"]
ITEM = {"case": "k", "group": "ERROR", "fen": FEN, "pair": ["g8f6", "f7f6"], "gap_cp": [100] * 4, "bands_cp": [5] * 4,
        "lines": [["g8f6", "d2d3"], WORSE],
        "option": {"line": "worse", "ply": 1, "uci": "d2d4", "san": "d4", "side": "white", "moves": ["wPd3d4", "wPd2d4"], "blocked_cp": [0] * 4}}
THREAT, IDEA = "d4e5", "d7d5"


def world(score, worse_line=lambda bans: WORSE):
    """score(bans, move, depth) for the pair; after a pass the best move is THREAT or IDEA."""
    def make(moves=()):
        return contextlib.nullcontext((tuple(moves), None))

    def observe(engine, fen, moves, depth):
        names = [m.uci() for m in moves]
        if fen == FEN:
            m = names[0]
            return {"cp": score(engine, m, depth), "best": m, "exact": True, "pv": worse_line(engine) if m == "f7f6" else ITEM["lines"][0]}
        best = next((x for x in (THREAT, IDEA) if x in names and len(names) > 1), names[0])
        cost = -200 if names == [IDEA] else 0
        return {"cp": cost, "best": best, "exact": True, "pv": [best]}
    return make, mock.patch.object(R, "observe", observe)


def gap(rule):
    return lambda bans, move, depth: 0 if move == "g8f6" else -rule(set(bans), depth)


D4, T, P = "wPd2d4", "wPd4e5", "bPd7d5"


def ask(rule, lines=lambda bans: WORSE):
    make, patch = world(gap(rule), lines)
    with patch:
        return Y.explore(make, ITEM)


class StrengthTests(unittest.TestCase):
    def yes(self, r):
        return {k: r[k]["yes"] for k in Y.KINDS}

    def test_threat_only(self):
        r = ask(lambda b, d: 0 if D4 in b or T in b else 100)
        self.assertEqual(self.yes(r), {"WINS": False, "THREATENS": True, "STOPS": False})
        self.assertEqual((r["THREATENS"]["uci"], r["THREATENS"]["old"]), (THREAT, False))
        self.assertFalse(any(c["yes"] for c in r["controls"].values()))

    def test_stop_only(self):
        r = ask(lambda b, d: 0 if D4 in b and P not in b else 100)
        self.assertEqual(self.yes(r), {"WINS": False, "THREATENS": False, "STOPS": True})
        self.assertEqual(r["STOPS"]["after"]["fate"], "ANSWERED")

    def test_neither(self):
        self.assertEqual(self.yes(ask(lambda b, d: 0 if D4 in b else 100)), dict.fromkeys(Y.KINDS, False))

    def test_one_bad_depth_refuses(self):
        r = ask(lambda b, d: 0 if D4 in b or (T in b and d != 14) else 100)
        self.assertFalse(r["THREATENS"]["yes"])
        r = ask(lambda b, d: 0 if D4 in b and (P not in b or d == 13) else 100)
        self.assertFalse(r["STOPS"]["yes"])

    def test_a_move_that_is_still_good_is_not_stopped(self):
        with mock.patch.object(R, "fate", lambda *a: {"fate": "STILL_GOOD", "cost_cp": [0] * 4}):
            r = ask(lambda b, d: 0 if D4 in b and P not in b else 100)
        self.assertEqual((r["STOPS"]["restored"], r["STOPS"]["yes"]), (True, False))

    def test_wins_needs_every_depth_and_the_right_side(self):
        quiet = ["f7f6", "b1c3", "d7d6", "d2d3"]
        free = ["f7f6", "d2d4", "d7d6", "d4e5", "h7h6", "h2h3"]  # White is a pawn up
        rule = lambda b, d: 0 if D4 in b else 100
        r = ask(rule, lambda b: quiet if D4 in b else free)
        self.assertEqual((r["WINS"]["yes"], r["WINS"]["points"]), (True, 1))
        self.assertFalse(r["controls"]["WINS"]["yes"])
        r = ask(rule, lambda b: free if D4 in b else quiet)
        self.assertEqual((r["WINS"]["yes"], r["controls"]["WINS"]["yes"]), (False, True))
        self.assertEqual([W.won([1, 1], [0, 1]), W.won([1, None], [0, 0]), W.won([2, 1], [0, 0])], [0, 0, 1])

    def test_no_pass_in_check(self):
        board = chess.Board("4k3/8/8/8/8/8/4R3/4K3 b - - 0 1")
        self.assertIsNone(W.passed(board))
        self.assertTrue(W.passed(chess.Board(FEN)).is_valid())


def rows(n=100, hit=30, ctrl=0, kind="THREATENS", exact=True, second=0):
    out = []
    for i in range(n):
        r = {"group": "ERROR", "option": {"line": "worse"}, "second": {"yes": i < second}, "controls": {k: {"yes": False} for k in Y.KINDS}, **{k: {"yes": False, "moves": []} for k in Y.KINDS}}
        r[kind] = {"yes": i < hit, "moves": [], "exact": exact}
        r["controls"][kind] = {"yes": i < ctrl}
        out.append(r)
    return out


class VerdictTests(unittest.TestCase):
    def verdict(self, *args, kind="THREATENS", solved=None, gate=True, **kw):
        k = Y.analyze(rows(*args, kind=kind, **kw), rows(30, 15, kind=kind) if solved is None else solved, {"engine": {"pass": gate}}, 400)["kinds"][kind]
        return k["status"], k["offer"]

    def test_offer(self):
        for kind in Y.KINDS:
            self.assertEqual(self.verdict(kind=kind), ("ADDS", True))
        self.assertEqual(self.verdict(100, 30, 30), ("INCONCLUSIVE", False))
        self.assertEqual(self.verdict(100, 50, 12), ("ADDS", False))
        self.assertEqual(self.verdict(100, 1), ("CLOSED", False))
        self.assertEqual(self.verdict(79), ("HOLD", False))
        self.assertEqual(self.verdict(gate=False), ("HOLD", False))
        self.assertEqual(self.verdict(solved=rows(30, 5)), ("ADDS", False))
        self.assertEqual(self.verdict(solved=rows(30, 15, exact=False)), ("ADDS", False))

    def test_threat_is_special_only_if_the_second_best_move_is_not_enough(self):
        special = lambda n: Y.analyze(rows(second=n), [], {"engine": {"pass": True}}, 100)["second"]["threat_is_special"]
        self.assertEqual([special(14), special(15)], [True, False])


if __name__ == "__main__":
    unittest.main()
