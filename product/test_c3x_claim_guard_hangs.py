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
