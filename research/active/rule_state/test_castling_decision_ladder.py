import unittest

import castling_decision_ladder as L
from castling_edge_atlas import gate_depth_ladder
from test_castling_edge_atlas import ladder


def row(i, gap_fn, moved_fn, group="NOW", with17=None):
    real = ladder(gap_fn)
    gate = gate_depth_ladder(real)
    r = {"case": str(i), "group": group, "fen": "x w KQkq - 0 1", "gate": gate, "full_rights_best_is_castling": False,
         "placebo": L.placebo_edges(real, ladder(moved_fn), gate["noise"])}
    if with17:
        r["gate17"] = gate_depth_ladder(ladder(with17))
    return r


strong = lambda mask, depth: -20 if mask & 1 else 20
flat = lambda mask, depth: 2


class DecisionLadderTests(unittest.TestCase):
    def test_rights_effect_without_placebo_effect(self):
        out = L.analyze([row(i, strong, strong, with17=strong) for i in range(12)])
        self.assertEqual((out["V"]["status"], out["E"]["status"], out["E"]["mean"]), ("GATE_VALID", "RIGHTS_DETECTED", .25))
        self.assertEqual((out["R"]["edges"], out["R"]["replicated"]), (96, 96))
        self.assertEqual(out["resolved_by_side"], {"own": [96, 192], "opponent": [0, 192]})

    def test_opposite_effect_in_the_other_engine_is_not_replication(self):
        out = L.analyze([row(i, strong, strong, with17=lambda m, d: -strong(m, d)) for i in range(12)])
        self.assertEqual((out["R"]["replicated"], out["R"]["same_sign"]), (0, 0))

    def test_no_effect_and_too_few_positions(self):
        self.assertEqual(L.analyze([row(i, flat, flat) for i in range(12)])["E"]["status"], "NOT_DETECTED")
        self.assertEqual(L.analyze([row(i, strong, strong) for i in range(9)])["E"]["status"], "HOLD")

    def test_placebo_that_passes_the_gate_invalidates_it(self):
        out = L.analyze([row(i, strong, lambda m, d: 60) for i in range(12)])
        self.assertEqual((out["V"]["status"], out["E"]["status"]), ("GATE_INVALID", "HOLD"))

    def test_unmeasured_positions_are_held_not_scored(self):
        held = {"case": "h", "group": "PREP", "fen": "x w KQkq - 0 1", "gate": {"status": "HOLD_BAND_UNMEASURED"}}
        out = L.analyze([row(i, strong, strong) for i in range(12)] + [held] * 5)
        self.assertEqual((out["E"]["positions"], out["gate_status"]["HOLD_BAND_UNMEASURED"]), (12, 5))

    def test_selection_takes_positions_before_first_castling(self):
        try:
            import chess
        except ModuleNotFoundError:
            self.skipTest("python-chess missing: HOLD")
        games = [f"e2e4 e7e5 g1f3 {x} f1c4 h7h6 {'e1g1' if ok else 'e1e2'}".split()
                 for x in ("f8c5", "g8f6", "d7d6", "b8c6", "a7a6") for ok in (1, 0)]
        rows = L.select(games, 2)
        self.assertEqual([r["group"] for r in rows], ["NOW", "NOW", "PREP", "PREP"])
        for r in rows:
            b = chess.Board(r["fen"])
            self.assertEqual((b.castling_xfen(), any(b.is_castling(m) for m in b.legal_moves)), ("KQkq", r["group"] == "NOW"))
        self.assertEqual(L.bump(rows[0]["fen"]).split()[4], str(int(rows[0]["fen"].split()[4]) + 1))


if __name__ == "__main__":
    unittest.main()
