import unittest
import chess
from c3x_conditional_plan_witness import compile_plan,render_ko,trace
class ConditionalPlanTests(unittest.TestCase):
    def test_repeated_pawn_advance(self):
        b=chess.Board("r1bqr1k1/pp1n1pbp/2p2np1/3p4/3Pp3/1PN1P1P1/PBPNQPBP/2KR3R b - - 1 11")
        paths=[["b7b5","g3g4","b5b4","c3a4","d7b6"],["b7b5","g2f1","b5b4","c3b1","a7a5"]]
        p={"recommendation":{"uci":"b7b5","san":"b5","pv":["b7b5","f2f3","e4f3","g2f3","d7b6","g3g4","b5b4","c3b1"]},
           "paths":[{"trace":t} for t in paths],"coverage":[{"trace":["b7b5"],"legal":39,"replies":["g3g4","g2f1"]}]}
        q=compile_plan(b,p);r=q["repeated_own_action"]
        self.assertEqual(r["san"],"b4");self.assertEqual(r["main_pv_occurrences"],[7])
        self.assertFalse(q["pv_first_reply_in_sample"])
        self.assertEqual(r["new_attacks_in_all_paths"],[{"square":"c3","piece":"나이트","next_reply_moves_target_count":2}])
        self.assertIn("나이트",render_ko(q))
    def test_illegal_trace(self):
        with self.assertRaisesRegex(ValueError,"R88B_REPLAY"):trace(chess.Board(),["e2e5"])
    def test_no_false_common_plan(self):
        b=chess.Board();p={"recommendation":{"uci":"e2e4","san":"e4","pv":["e2e4","e7e5","g1f3"]},
        "paths":[{"trace":["e2e4","e7e5","g1f3"]},{"trace":["e2e4","c7c5","d2d4"]}],
        "coverage":[{"trace":["e2e4"],"legal":20,"replies":["e7e5","c7c5"]}]}
        self.assertIsNone(compile_plan(b,p)["repeated_own_action"])
if __name__=="__main__":unittest.main()
