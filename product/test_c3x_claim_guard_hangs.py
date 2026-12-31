"""Hangs / blunder-ABSTAIN tests for the claim guard (SYNTHETIC fixtures, no engine)."""
import unittest

import chess

import c3x_claim_guard as guard

FEN = "2r3k1/pp3ppp/4p3/3pP3/3P4/2R2N2/PP3PPP/6K1 w - - 0 1"
START = chess.STARTING_FEN

def _cand(uci, san, cp, labels=None, main_uci=None, main_san=None, mat=None):
    main_uci, main_san = main_uci or [uci], main_san or [san]
    mat = mat or [0] * len(main_uci)
    return {"uci": uci, "san": san, "labels": labels or [],
            "score": {"cp": cp, "mate": None, "bound": "none", "depth": 20},
            "human_probability": None,
            "main": {"uci": main_uci, "san": main_san, "frames": [], "events": [], "material_delta": mat, "targets": []},
            "replies": [], "legal_replies": 18, "repeated": None, "shared_plans": [], "recurring_targets": []}

def _report(best, candidates, fen=FEN):
    cp = candidates[0]["score"]["cp"]
    return {"schema": "c3x-assistant-v1", "fen": fen, "history": [], "best": best,
            "recommendation_score": {"cp": cp, "mate": None, "bound": "none", "depth": 20},
            "candidates": candidates, "policy_available": False, "explanation": "FALLBACK"}

BLUNDER = _cand("c3c7", "Rc7", -550, [], ["c3c7", "c8c7", "f3e1"], ["Rc7", "Rxc7", "Ne1"], [0, -500, -500])
REP_HONEST = _report("f3e1", [_cand("f3e1", "Ne1", 0, ["추천"]), BLUNDER])
REP_BLUNDER_BEST = _report("c3c7", [_cand("c3c7", "Rc7", -550, ["추천"],
                                         ["c3c7", "c8c7", "f3e1"], ["Rc7", "Rxc7", "Ne1"], [0, -500, -500])])
REP_START = _report("g1f3", [_cand("g1f3", "Nf3", 88, ["추천"])], fen=START)
REP_PAWN_HANG = _report("e3e4", [_cand("e3e4", "e4", 0, ["추천"])],
                        fen="6k1/pp3ppp/4p3/3p4/3P4/4PN2/PP3PPP/6K1 w - - 0 1")

def _one(report, sentence):
    result = guard.guard_explanation(report, sentence, source="model_draft")
    return result, result["sentences"][0]

class HangsAbstainTests(unittest.TestCase):
    def test_true_blunder_sentence_is_not_stripped_when_report_recommends_blunder(self):
        # Report-relative score gap is 0, but ...Rxc7 wins the rook (-500 cp).
        _, s = _one(REP_BLUNDER_BEST, "Rc7 is a blunder.")
        self.assertEqual((s["verdict"], s["action"]), ("SUPPORTED", "keep"))
        self.assertEqual(s["claims"][0]["kind"], "move_quality")
        self.assertEqual(s["claims"][0]["expected"]["board_hang_capture"], "Rxc7")
        self.assertEqual(s["claims"][0]["expected"]["board_hang_drop_cp"], -500)
        for sentence in ("Rc7는 블런더입니다.", "Rc7 is a blunder because Rxc7 wins the rook."):
            _, got = _one(REP_BLUNDER_BEST, sentence)
            self.assertEqual((got["verdict"], got["action"]), ("SUPPORTED", "keep"), sentence)
        _, s2 = _one(REP_HONEST, "Rc7 is a blunder.")
        self.assertEqual((s2["verdict"], s2["action"]), ("SUPPORTED", "keep"))

    def test_plan_and_activity_sentences_on_a_hanging_move_abstain(self):
        for report in (REP_HONEST, REP_BLUNDER_BEST):
            for sentence in ("Rc7 activates the rook on the seventh rank.",
                             "Rc7는 룩을 7랭크로 올려 활동성을 높이는 계획입니다."):
                with self.subTest(sentence=sentence, best=report["best"]):
                    _, s = _one(report, sentence)
                    self.assertEqual((s["verdict"], s["action"], s["label"]),
                                     ("ABSTAIN", "keep_labeled", "BLUNDER_HANGS_ABSTAIN"))
                    self.assertTrue(s["abstain"])
                    claim = s["claims"][0]
                    self.assertEqual((claim["kind"], claim["status"]), ("move_hangs", "ABSTAIN"))
                    self.assertEqual(claim["observed"], {"capture": "Rxc7", "drop_cp": -500})
                    self.assertEqual(claim["reason"], "MOVED_PIECE_HANGS_NEXT_PLY")
        self.assertIn("ABSTAIN", guard.VERDICTS)

    def test_false_best_move_claim_is_still_refuted_even_with_hangs_claim(self):
        _, s = _one(REP_HONEST, "추천수는 Rc7입니다.")
        self.assertEqual((s["verdict"], s["action"]), ("REFUTED", "strip"))

    def test_english_attacks_pattern_is_symmetric_with_korean(self):
        _, en = _one(REP_HONEST, "Rc7 attacks b7.")
        _, ko = _one(REP_HONEST, "Rc7가 b7의 폰을 공격합니다.")
        for got in (en, ko):
            self.assertEqual((got["verdict"], got["action"]), ("SUPPORTED", "keep"))
            self.assertEqual(got["claims"][0]["kind"], "piece_attacks")
        _, en_piece = _one(REP_HONEST, "Rc7 attacks the b7 pawn.")
        self.assertEqual(en_piece["verdict"], "SUPPORTED")
        _, foil = _one(REP_HONEST, "Rc7 attacks h8.")
        self.assertEqual((foil["verdict"], foil["action"]), ("REFUTED", "strip"))
        self.assertEqual(foil["claims"][0]["reason"], "TARGET_SQUARE_NOT_ATTACKED")

    def test_non_hanging_and_small_loss_controls_do_not_abstain(self):
        _, quiet = _one(REP_START, "Nf3 looks natural.")
        self.assertEqual((quiet["verdict"], quiet["label"]), ("UNVERIFIABLE", "UNVERIFIABLE_CLAIM"))
        self.assertFalse(quiet["abstain"])
        # Equal knight trade: 1.Nf3 Nxf3 2.gxf3 loses nothing.
        trade_fen = "rnbqkb1r/pppp1ppp/8/4p3/3n4/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        _, trade = _one(_report("g1f3", [_cand("g1f3", "Nf3", 0)], fen=trade_fen),
                        "Nf3 activates the knight.")
        self.assertEqual(trade["verdict"], "UNVERIFIABLE")
        self.assertNotEqual(trade["label"], "BLUNDER_HANGS_ABSTAIN")
        # A pawn lost (-100 cp) is below the 300 cp blunder threshold.
        _, pawn = _one(REP_PAWN_HANG, "e4 begins the plan.")
        self.assertEqual(pawn["verdict"], "UNVERIFIABLE")
        self.assertNotEqual(pawn["label"], "BLUNDER_HANGS_ABSTAIN")

if __name__ == "__main__":
    unittest.main()
