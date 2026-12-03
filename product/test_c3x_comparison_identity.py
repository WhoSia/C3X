import unittest
import chess
from c3x_comparison_identity import ComparisonIdentity,EvidenceReceipt
class IdentityTests(unittest.TestCase):
    def test_equal_fen_and_length_not_equal_history(self):
        a=chess.Board();b=chess.Board()
        for u in ["g1f3","g8f6","b1c3","b8c6"]:a.push_uci(u)
        for u in ["b1c3","b8c6","g1f3","g8f6"]:b.push_uci(u)
        self.assertEqual(a.fen(),b.fen())
        i=ComparisonIdentity.from_board(a,"e2e4","d2d4")
        self.assertNotEqual(i,ComparisonIdentity.from_board(b,"e2e4","d2d4"))
        with self.assertRaises(ValueError):i.validate(b)
        self.assertTrue(i.validate(a))
    def test_pair_and_origin_bound(self):
        b=chess.Board();i=ComparisonIdentity.from_board(b,"e2e4","d2d4")
        self.assertNotEqual(i,ComparisonIdentity.from_board(b,"d2d4","e2e4"))
        with self.assertRaises(ValueError):i.check_narrative({"roots":[{"uci":"d2d4"},{"uci":"e2e4"}]})
        p=EvidenceReceipt(i,"CANDIDATE_COMPARISON","test").payload()
        p["identity"]["history_uci"].append("e2e4")
        self.assertEqual(i.history,())
    def test_plan_certificate_rejects_forged_history(self):
        b=chess.Board();i=ComparisonIdentity.from_board(b,"e2e4","d2d4")
        roots=[{"uci":"e2e4","local_certificates":[{"certificate":{"root_fen":i.fen,"history_origin_fen":i.origin_fen,"history_uci":["a2a3"],"trace_uci":["e2e4"]}}]},{"uci":"d2d4"}]
        with self.assertRaises(ValueError):i.check_plan_roots(roots)
if __name__=="__main__":unittest.main()
