import unittest
import chess
from c3x_human_contrast import full_policy,select_alternative,facts,preference,contrast,render_ko
class HumanContrastTests(unittest.TestCase):
    def test_full_policy_and_omission(self):
        b=chess.Board();moves=list(b.legal_moves);items=[{"move":m,"policy":1/len(moves)} for m in moves]
        p=full_policy(b,items);self.assertEqual(len(p),20)
        self.assertNotEqual(select_alternative(p,"e2e4"),"e2e4")
        with self.assertRaises(ValueError):full_policy(b,items[:-1])
        with self.assertRaises(ValueError):full_policy(b,items+[items[0]])
    def test_pawn_distinction_and_bound(self):
        b=chess.Board();self.assertEqual(facts(b,"a2a4")["attacks"],["b5"]);self.assertEqual(facts(b,"a2a3")["attacks"],["b4"])
        cp=lambda n:{"kind":"CP","bound":"none","cp":n}
        self.assertEqual(preference({"10":cp(9),"40":cp(11)},{"10":cp(0),"40":cp(0)})["status"],"ENGINE_CANDIDATE_AHEAD")
        self.assertEqual(preference({"10":cp(9),"40":cp(-1)},{"10":cp(0),"40":cp(0)})["status"],"MIXED_OR_TIED")
        self.assertEqual(preference({"10":{"kind":"BOUND","bound":"upper","cp":None}},{"10":cp(0)})["status"],"UNRESOLVED")
    def test_evidence_and_korean(self):
        b=chess.Board();p=full_policy(b,[{"move":m,"policy":.05} for m in b.legal_moves])
        score=lambda u,n:{"kind":"CP","bound":"none","cp":n,"pv_uci":[u,"e7e5"]}
        packet=contrast(b,"a2a4","a2a3",{"1800":p},{"a2a4":{"10000":score("a2a4",10)},"a2a3":{"10000":score("a2a3",0)}})
        self.assertEqual(packet["geometric_difference"]["engine_only_attacked_squares"],["b5"])
        self.assertIn("입증하지 못했다",render_ko(packet))
        with self.assertRaises(ValueError):contrast(b,"a2a4","a2a3",{"1800":p},{"a2a4":{"10000":score("a2a3",10)},"a2a3":{"10000":score("a2a3",0)}})
    def test_same_queen_move_pin(self):
        from c3x_038_r86b_response_witness import illegal_reason
        b=chess.Board("8/3r1p2/2R1pkp1/8/3r1P2/Q6P/5P2/6K1 w - - 3 51")
        a=b.copy();a.push_san("Qc3")
        c=b.copy();c.push_san("Qe3")
        m=chess.Move.from_uci("d4d5")
        self.assertNotIn(m,a.legal_moves);self.assertIn(m,c.legal_moves)
        self.assertIn("c3의 퀸",illegal_reason(a,m));self.assertIn("f6의 킹",illegal_reason(a,m))
if __name__=="__main__":unittest.main()
