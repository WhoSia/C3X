import json
import tempfile
import unittest
from pathlib import Path

import castling_claim_fresh as F
import c3x_castling_claim as K

OK = {k: {"pass": True} for k in ("G1", "G2", "G3")}
flat = lambda v: [v] * 5


def rows(block=0, wrong=1, placebo="UNRESOLVED", n=30, sign=1):
    out = []
    for i in range(n):
        s = sign if i % 2 else -sign
        full, without = flat(50 * s), flat(0)
        bands = [{"band_cp": 10}] * 5
        blocked = flat(round(50 * s * block))
        e = {"right": "K", "without_cp": without, "blocked_cp": blocked, **K.judge(full, without, blocked, bands),
             "wrong": {"right": "Q", "full_cp": flat(round(50 * s * wrong)), "without_cp": without}}
        quiet = {"right": "Q", "without_cp": full, "blocked_cp": None, **K.judge(full, full, None, bands)}
        out.append({"case": str(i), "group": "FIRST_NOW", "status": "MEASURED", "full_cp": full, "bands": bands, "rights": [e, quiet], "placebo": [placebo] * 3})
    return out


class FreshTests(unittest.TestCase):
    def verdicts(self, *a, gates=OK, **k):
        r = F.analyze(rows(*a, **k), gates)
        return r["V"]["status"], r["N"]["status"], r["W"]["status"]

    def test_verdicts(self):
        self.assertEqual(self.verdicts(), ("BAND_VALID", "REPLICATED", "BLOCK_IS_SPECIFIC"))
        self.assertEqual(self.verdicts(1, 0), ("BAND_VALID", "REFUTED", "NOT_SPECIFIC"))
        mixed = rows(.5, 1)
        for r in mixed[::4]:
            r["rights"][0]["wrong"]["full_cp"] = flat(0)
        out = F.analyze(mixed, OK)
        self.assertEqual((out["N"]["status"], out["W"]["status"]), ("MIXED", "INCONCLUSIVE"))

    def test_an_edit_that_kills_every_shift_is_exposed(self):
        r = F.analyze(rows(0, 0), OK)
        self.assertEqual((r["N"]["status"], r["W"]["status"]), ("REPLICATED", "NOT_SPECIFIC"))
        self.assertEqual(r["misattributed_if_wrong_right_blocked"], [30, 30])

    def test_holds(self):
        self.assertEqual(self.verdicts(placebo="RESOLVED_SHIFT"), ("BAND_INVALID", "HOLD", "HOLD"))
        self.assertEqual(self.verdicts(n=9), ("HOLD", "HOLD", "HOLD"))
        self.assertEqual(self.verdicts(gates={**OK, "G3": {"pass": False}}), ("HOLD",) * 3)

    def test_group_counts(self):
        g = F.analyze(rows(), OK)["groups"]["FIRST_NOW"]
        self.assertEqual((g["rights"], g["resolved"], g["supported"]), (60, 30, 30))

    def test_checkpoint_skips_a_torn_line_and_refuses_another_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.jsonl"
            self.assertEqual(F.resume(path, "e"), {})
            path.write_text(json.dumps({"engine": "e", "case": "a", "repeat": 1, "row": {"x": 1}}) + '\n{"engine": "e", "ca')
            self.assertEqual(F.resume(path, "e"), {("a", 1): {"x": 1}})
            with self.assertRaisesRegex(ValueError, "CHECKPOINT_ENGINE"):
                F.resume(path, "other")

    def test_wrong_right(self):
        self.assertEqual([F.wrong_right("KQkq", r) for r in "KQkq"], list("QKqk"))
        self.assertEqual((F.wrong_right("Kkq", "K"), F.wrong_right("k", "k")), ("k", None))

    def test_positions(self):
        game = "e2e4 e7e5 g1f3 g8f6 f1c4 f8c5 e1g1 d7d6 d2d3 e8g8".split()
        fens = {g: F.position(game, g) for g in F.GROUPS}
        rights = {g: f and f.split()[2] for g, f in fens.items()}
        self.assertEqual(rights, {"FIRST_NOW": "KQkq", "FIRST_PREP": "KQkq", "SECOND_NOW": "kq", "SECOND_PREP": "kq"})
        self.assertEqual([fens[g].split()[5] for g in F.GROUPS], ["4", "3", "5", "4"])
        self.assertIsNone(F.position(game[:8], "SECOND_NOW"))
        # Castling back to back: two plies earlier the first one had not happened.
        self.assertIsNone(F.position("e2e4 e7e5 g1f3 g8f6 f1c4 f8c5 e1g1 e8g8".split(), "SECOND_PREP"))
        # A king that has moved: rights are not all present before castling.
        self.assertIsNone(F.position("e2e4 e7e5 e1e2 g8f6 e2e1 f8c5 a2a3 e8g8".split(), "FIRST_NOW"))

    def test_selection_is_order_free_and_excludes_used_games(self):
        tail = ["a2a3", "b2b3", "c2c3", "d2d3", "h2h3", "g2g3"]
        games = [f"g1f3 {b} g2g3 {c} f1g2 g8f6 e1g1 f8e7 {t} e8g8".split() for t in tail[:5] for b, c in (("e7e6", "d7d6"), ("e7e6", "a7a6"))]
        a, b = F.select(games, set(), 1), F.select(games[::-1], set(), 1)
        self.assertEqual(a, b)
        self.assertEqual([r["group"] for r in a], list(F.GROUPS))
        # Games that differ only after the position share it, so all are excluded.
        used = {" ".join(g) for g in games if F.position(g, "FIRST_NOW") == a[0]["fen"]}
        self.assertNotIn(a[0]["fen"], [r["fen"] for r in F.select(games, used, 1)])


if __name__ == "__main__":
    unittest.main()
