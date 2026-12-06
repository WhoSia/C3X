import unittest
import chess
from c3x_game_review import review_game, choose_cards, line_frames
from test_c3x_explain_two_moves import SimulatedEngine

GAME = '[Event "Development fixture"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *'

class ReviewTests(unittest.TestCase):
    def test_complete_review_and_replay(self):
        engine = SimulatedEngine()
        result = review_game(GAME, engine, max_cards=3)
        self.assertEqual(result["summary"]["total_plies"], 6)
        self.assertEqual(result["summary"]["compared"], 6)
        self.assertEqual(result["summary"]["scan_engine_calls"], 18)
        self.assertEqual(len(result["cards"]), 3)
        self.assertEqual([r["ply"] for r in result["timeline"]], list(range(1,7)))
        for row in result["timeline"]:
            sign = 1 if row["side_to_move"] == "white" else -1
            self.assertEqual(row["white_played_cp"], sign * row["played_search"]["mover_cp_or_null_if_mate"])
        for card in result["cards"]:
            self.assertEqual(card["history_ply_count"], card["ply"]-1)
            self.assertEqual(len(card["branches"]), 2)
            self.assertEqual(card["candidate_hypotheses"]["receipt"]["identity"],card["evidence_receipt"]["identity"])
            self.assertFalse(card["candidate_hypotheses"]["preference_explained"])
            self.assertEqual(card["capture_graph"]["receipt"]["identity"],card["evidence_receipt"]["identity"])
            self.assertFalse(card["capture_graph"]["causal_preference_proven"])
            self.assertEqual(card["relation_graph"]["receipt"]["identity"],card["evidence_receipt"]["identity"])
            self.assertEqual([x["fen"] for x in card["relation_graph"]["children"]],[x["pv"][0]["fen"] for x in card["branches"]])
            receipt=card["evidence_receipt"];self.assertEqual(receipt["identity"]["history_uci"],[r["played_uci"] for r in result["timeline"][:card["ply"]-1]])
            self.assertEqual(card["engine_report"]["depth_stability"]["status"], "UNRESOLVED")
            self.assertTrue(all(x["pv"] for x in card["branches"]))
            timeline=card["strategy_timeline"]
            self.assertEqual(timeline["history_uci"],receipt["identity"]["history_uci"])
            self.assertEqual([x["uci"] for x in timeline["roots"]],receipt["identity"]["pair"])
            self.assertIn("추천수의 의미와 시간적 변화",card["markdown"])
        self.assertFalse(result["all_legal_moves_scored"])
        self.assertIn("대국 전체 복기",result["markdown"])

    def test_quiet_reservation_and_unique_cards(self):
        rows=[dict(ply=i,status="COMPARED",quiet=q,gap_cp=g) for i,q,g in
              [(1,False,450),(2,False,300),(3,True,55),(4,True,-70),(5,True,12),(6,False,None)]]
        selected=choose_cards(rows,3)
        self.assertEqual([r["ply"] for r,_ in selected],[1,3,4])
        self.assertEqual(sum(reason=="QUIET_30_100" for _,reason in selected),2)

    def test_invalid_input_never_searches(self):
        engine=SimulatedEngine()
        for pgn,n in [(GAME,0),(GAME,True),("",3)]:
            with self.assertRaises(ValueError):
                review_game(pgn,engine,max_cards=n)
        self.assertEqual(engine.calls,0)

    def test_illegal_pv_rejected(self):
        with self.assertRaisesRegex(ValueError,"ILLEGAL_PV"):
            line_frames(chess.Board(),["e2e5"])

if __name__=="__main__":
    unittest.main()
