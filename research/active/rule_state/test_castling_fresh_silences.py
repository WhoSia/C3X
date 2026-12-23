import contextlib
import unittest
from unittest import mock

import chess

import c3x_reason_check as R
import fresh_silences as S

FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
LINES = [["g8f6", "d2d3", "f8c5", "e1g1", "e8g8", "c2c3", "d7d6"], ["f7f6", "d2d4", "e5d4", "f3d4", "f8c5", "d4c6"]]
ROOT = {"case": "k", "group": "ERROR", "fen": FEN, "pair": ["g8f6", "f7f6"]}


def fake(score):
    """make(), and an observe() whose cp for a move is score(bans, move, depth)."""
    def make(moves=()):
        return contextlib.nullcontext((tuple(moves), None))

    def observe(engine, fen, moves, depth):
        best = max(moves, key=lambda m: score(engine, m.uci(), depth))
        line = LINES[0] if best.uci() == "g8f6" else LINES[1]
        if "wPd2d4" in engine and best.uci() == "f7f6":
            line = ["f7f6", "b1c3"]
        return {"cp": score(engine, best.uci(), depth), "best": best.uci(), "exact": True, "pv": line}
    return make, mock.patch.object(R, "observe", observe)


def closing(*sets):
    """Gap 100 unless every move of one of the sets is forbidden."""
    return lambda bans, move, depth: 0 if move == "g8f6" else 0 if any(set(s) <= set(bans) for s in sets) else -100


def rows(n=100, hit=30, ctrl=0, kind="A", exact=True, group="ERROR"):
    s = lambda ok: {"status": "EXPLAINS" if ok else "NO"}
    empty = {k: [] for k in S.KINDS}
    return [{"group": group, "options": {**empty, kind: [{**s(i < hit), "exact": exact, "controls": [s(i < ctrl)]}]}} for i in range(n)]


class SilenceTests(unittest.TestCase):
    def test_statuses(self):
        cases = {"SILENT": closing(), "NAMED": closing(["wPd2d4"]), "NOISE": lambda b, m, d: 0 if m == "g8f6" or d == 14 else -100}
        for want, score in cases.items():
            make, patch = fake(score)
            with patch:
                self.assertEqual(S.silence(make, ROOT)["status"], want)
                full = R.check(make, FEN, ROOT["pair"])
            self.assertEqual(want == "NOISE", full["status"] == "NOT_SEPARATED")

    def test_order_is_turned_when_the_second_move_is_better(self):
        make, patch = fake(closing())
        with patch:
            got = S.silence(make, {**ROOT, "pair": ["f7f6", "g8f6"]})
        self.assertEqual((got["pair"], got["gap_cp"]), (["g8f6", "f7f6"], [100] * 4))

    def test_early_stop_agrees_with_the_product_rule(self):
        item = {**ROOT, "gap_cp": [100] * 4, "bands_cp": [5] * 4}
        for left in ([0, 0, 0, 0], [0, 0, 0, 51], [60, 0, 0, 0], [50] * 4, [97] * 4):
            make, patch = fake(lambda b, m, d: 0 if m == "g8f6" else -left[d - 12])
            with patch:
                self.assertEqual(S.explains(S.ban(make, item, ["x"])), R.judge(item["gap_cp"], left, item["bands_cp"])["status"] == "EXPLAINS")

    def explore(self, *sets):
        make, patch = fake(closing(*sets))
        with patch:
            return S.explore(make, S.silence(make, ROOT))["options"]

    def test_each_kind_finds_only_its_own_cause(self):
        named = lambda o: {k: any(map(S.explains, v)) for k, v in o.items()}
        self.assertEqual(named(self.explore(["wNf3d4"])), {"A": True, "B": False, "C": False})
        self.assertEqual(named(self.explore(["wPd2d4", "bBf8c5"])), {"A": False, "B": True, "C": False})
        self.assertEqual(named(self.explore(["wPd2d4", "wNb1c3"])), {"A": False, "B": False, "C": True})
        self.assertEqual(named(self.explore()), {"A": False, "B": False, "C": False})

    def test_controls_share_the_width_and_keep_one_true_move(self):
        o = self.explore()
        reply, follow = ["wPd2d4"], ["bBf8c5"]
        first, second = (c["moves"] for c in o["B"][0]["controls"])
        self.assertTrue(set(follow) < set(first) and not set(reply) & set(first))
        self.assertTrue(set(reply) < set(second) and not set(follow) & set(second))
        third = o["C"][0]["controls"][0]["moves"]
        self.assertTrue(set(reply) < set(third) and "wNb1c3" not in third)

    def verdict(self, *args, solved=None, gate=True, kind="A"):
        k = S.analyze(rows(*args, kind=kind), rows(30, 15, kind=kind) if solved is None else solved, {"engine": {"pass": gate}}, 400)["kinds"][kind]
        return k["status"], k["offer"]

    def test_offer_needs_effect_specificity_and_truth(self):
        self.assertEqual(self.verdict(), ("ADDS", True))
        self.assertEqual(self.verdict(kind="B"), ("ADDS", True))
        self.assertEqual(self.verdict(100, 30, 30), ("INCONCLUSIVE", False))
        self.assertEqual(self.verdict(100, 40, 8), ("ADDS", False))
        self.assertEqual(self.verdict(100, 1), ("CLOSED", False))
        self.assertEqual(self.verdict(79), ("HOLD", False))
        self.assertEqual(self.verdict(gate=False), ("HOLD", False))
        self.assertEqual(self.verdict(solved=rows(30, 5)), ("ADDS", False))
        self.assertEqual(self.verdict(solved=rows(30, 15, exact=False)), ("ADDS", False))


if __name__ == "__main__":
    unittest.main()
