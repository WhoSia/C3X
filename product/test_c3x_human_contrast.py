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
if __name__=="__main__":unittest.main()
