import copy
import unittest
import chess
from c3x_legal_relation_responses import LegalRelationResponses, branch_response, markdown
from c3x_relational_contrast import RelationalContrast

class P23Tests(unittest.TestCase):
    def test_indirect_attack_and_reversal(self):
        board=chess.Board("4k3/8/8/8/r2N3R/8/8/4K3 w - - 0 1")
        obj=LegalRelationResponses()
        g=RelationalContrast().build(board,"d4f5","e1e2")
        p=obj.build(board,"d4f5","e1e2",relation_graph=g)
        e=next(x for x in p["edges"] if x["squares"]==["a4","h4"])
        self.assertEqual([x["status"] for x in e["branches"]],["LEGAL_CAPTURE","GEOMETRY_ABSENT"])
        self.assertEqual(e["branches"][0]["legal_captures"][0]["uci"],"a4h4")
        self.assertEqual(e["branches"][0]["legal_captures"][0]["sample_status"],"NOT_MEASURED")
        self.assertTrue(obj.verify(board,p,relation_graph=g))
        reverse=obj.build(board,"e1e2","d4f5")
        self.assertEqual(next(x for x in reverse["edges"] if x["id"]==e["id"])["branches"],e["branches"][::-1])
        bad=copy.deepcopy(p);bad["edges"][0]["branches"].reverse()
        with self.assertRaises(ValueError):obj.verify(board,bad)
        self.assertIn("합법 포획",markdown(p,["A","B"]))
    def test_pin_and_promotions(self):
        b=chess.Board("4r1k1/8/3p4/8/4N3/8/8/4K3 w - - 0 1")
        r=branch_response(b,{"squares":["e4","d6"]},True)
        self.assertEqual(r["status"],"GEOMETRIC_NOT_LEGAL")
        self.assertTrue(r["attacker_pinned"])
        b=chess.Board("1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        r=branch_response(b,{"squares":["a7","b8"]},True)
        self.assertEqual({m["uci"] for m in r["legal_captures"]},{"a7b8q","a7b8r","a7b8b","a7b8n"})
        probe={"opponent_replies_total":b.legal_moves.count(),"reply_lines":[{"opponent_reply_uci":"a7b8q"}]}
        r=branch_response(b,{"squares":["a7","b8"]},True,probe)
        self.assertEqual(sum(m["sample_status"]=="SAMPLED" for m in r["legal_captures"]),1)
        self.assertEqual(sum(m["sample_status"]=="NOT_IN_SAMPLE" for m in r["legal_captures"]),3)
        probe["opponent_replies_total"]-=1
        with self.assertRaises(ValueError):branch_response(b,{"squares":["a7","b8"]},True,probe)

if __name__=="__main__":unittest.main()
