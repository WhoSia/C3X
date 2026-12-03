import unittest
import chess
from c3x_strategy_narrative import narrative, replay, late_material_witness
from c3x_game_review import line_frames
from c3x_rival_scout import select_distinct_rival
from test_c3x_explain_two_moves import SimulatedEngine


def branch(board, uci):
    frames=line_frames(board,uci)
    child=board.copy(stack=True)
    child.push_uci(uci[0])
    return {"san":frames[0]["san"],"pv":frames,"sampled":1,"total":child.legal_moves.count(),
            "replies":[{"frames":frames}]}


class NarrativeContracts(unittest.TestCase):
    def test_material_and_candidate_swap(self):
        b=chess.Board()
        b.push_san("e4");b.push_san("d5")
        a=branch(b,["e4d5","d8d5","b1c3"])
        c=branch(b,["g1f3","d5e4","f3g5"])
        r=narrative(b,[a,c]);s=narrative(b,[c,a])
        self.assertEqual(r["endpoint_material_cp"],[0,-100])
        self.assertEqual(s["endpoint_material_cp"],[-100,0])
        self.assertEqual(r["equal_horizon_plies"],3)
        self.assertEqual(r["roots"][0],s["roots"][1])
        self.assertEqual(r["roots"][1],s["roots"][0])
        self.assertIn("d5의 우리 폰",r["roots"][0]["replies"][0]["text"])
        self.assertIn("e4의 우리 폰",r["roots"][1]["replies"][0]["text"])
        self.assertTrue(r["not_forced_outcome"])

    def test_late_material_common_horizon_and_swap(self):
        def root(vals):
            return {"pv":[{"material_from_root_cp":v,"san":"ply"+str(i+1)} for i,v in enumerate(vals)]}
        a=root([0]*6+[100,0,300]);b=root([0]*8)
        x=late_material_witness([a,b],6)
        self.assertEqual(x["ply"],7)
        self.assertEqual(x["material_cp"],[100,0])
        self.assertEqual(x["common_end_ply"],8)
        self.assertEqual(x["common_end_material_cp"],[0,0])
        self.assertEqual(late_material_witness([b,a],6)["material_cp"],[0,100])
        self.assertIsNone(late_material_witness([a,root([0]*6)],6))

    def test_en_passant_capture_at_actual_victim_square(self):
        b=chess.Board()
        for san in ("e4","a6","e5","d5"):
            b.push_san(san)
        trace=replay(b,line_frames(b,["e5d6"]))
        self.assertEqual(trace[0]["capture_square"],"d5")
        self.assertEqual(trace[0]["material_change_cp"],100)

    def test_promotion_is_material_change_without_capture(self):
        b=chess.Board("7k/P7/8/8/8/8/8/7K w - - 0 1")
        e=replay(b,line_frames(b,["a7a8q"]))[0]
        self.assertIsNone(e["capture"])
        self.assertEqual(e["material_change_cp"],800)

    def test_reject_altered_frame(self):
        b=chess.Board()
        f=line_frames(b,["e2e4"])
        f[0]["fen"]=b.fen()
        with self.assertRaisesRegex(ValueError,"FRAME_MISMATCH"):
            replay(b,f)

    def test_deep_scout_opt_in(self):
        b=chess.Board();e=SimulatedEngine()
        for d in (9,14,18):
            r=select_distinct_rival(b,"e2e4",e,depth=d)
            self.assertEqual(r["depth"],d)
            self.assertTrue(all(x["depth"]==d for x in r["scout_candidates"]))
        with self.assertRaisesRegex(ValueError,"BAD_SCOUT_DEPTH"):
            select_distinct_rival(b,"e2e4",e,depth=22)
        self.assertEqual(e.calls,3)

if __name__=="__main__":unittest.main()
