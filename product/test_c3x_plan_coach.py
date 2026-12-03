import unittest
import chess
from c3x_plan_coach import produce, measures, observed_goals, verify_root
from c3x_recursive_strategy import tree_for_root
from c3x_goal_certificate import verify
from test_c3x_explain_two_moves import SimulatedEngine

class HistoryEngine(SimulatedEngine):
    def __init__(self,prefix):
        super().__init__();self.prefix=prefix
    def analyse(self,board,*args,**kwargs):
        if [m.uci() for m in board.move_stack[:len(self.prefix)]]!=self.prefix:
            raise AssertionError("history prefix lost")
        return super().analyse(board,*args,**kwargs)

class PlanCoachContracts(unittest.TestCase):
    def test_history_and_candidate_swap(self):
        b=chess.Board()
        for san in ("e4","e5","Nf3","Nc6"):b.push_san(san)
        prefix=[m.uci() for m in b.move_stack]
        e=HistoryEngine(prefix)
        a=produce(b,"f1b5","f1c4",e)
        s=produce(b,"f1c4","f1b5",e)
        self.assertEqual(a["history_ply_count"],4)
        self.assertEqual(a["roots"],list(reversed(s["roots"])))
        self.assertEqual([m.uci() for m in b.move_stack],prefix)
        self.assertFalse(a["all_replies_covered"])
        for r in a["roots"]:
            self.assertEqual(r["first_sampled"],2)
            self.assertEqual(len(r["paths"]),4)
            for p in r["paths"]:
                self.assertEqual(len(p["frames"]),5)
                self.assertIsNotNone(p["goals"])
            self.assertEqual(r["comparable_paths"],4)
            self.assertEqual(len(r["local_certificates"]),4)
            for receipt in r["local_certificates"]:
                if receipt["certificate"]:self.assertTrue(verify(b,receipt["certificate"]))
        for item in a["answers"]["first_reply_bounds"]:
            self.assertEqual(len(item["roots"]),2)
            for bound in item["roots"]:
                self.assertEqual(bound["confirmed"]+bound["refuted"]+bound["unresolved"],bound["total"])
        self.assertGreater(e.calls,0)

    def test_mate_terminal_not_goal_success(self):
        b=chess.Board("7k/5Q2/6K1/8/8/8/8/8 w - - 0 1")
        a=produce(b,"f7g7","f7e7",SimulatedEngine())
        r=a["roots"][0]
        self.assertEqual(r["first_total"],0)
        self.assertEqual(r["comparable_paths"],0)
        self.assertEqual(r["terminal_paths"],1)
        self.assertEqual(r["paths"][0]["terminal"],"1-0")
        self.assertIsNone(r["paths"][0]["goals"])
        self.assertEqual(r["repeated_in_samples"],[])

    def test_goal_baseline_is_increment_not_root_credit(self):
        b=chess.Board();b.push_san("e4");b.push_san("e5")
        old=measures(b,chess.WHITE)
        self.assertEqual(observed_goals(old,old),["material"])

    def test_altered_path_rejected(self):
        b=chess.Board();r=tree_for_root(b,chess.Move.from_uci("e2e4"),SimulatedEngine())
        r["tree"][0]["next_opponent_replies"][0]["trace_uci"][0]="d2d4"
        with self.assertRaisesRegex(ValueError,"P10_PATH_IDENTITY"):verify_root(b,r)

    def test_invalid_pair_before_engine(self):
        e=SimulatedEngine()
        for a,b in [("e2e4","e2e4"),("e2e5","d2d4")]:
            with self.assertRaises(ValueError):produce(chess.Board(),a,b,e)
        self.assertEqual(e.calls,0)

if __name__=="__main__":unittest.main()
