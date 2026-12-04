import unittest,math
import chess
from c3x_037_r84_move_order import contrast,branch
from c3x_037_r82c_transport import delta_interval,distance,interval,summarize
from c3x_037_r82c_native import score_receipt
from c3x_037_r85_reply_cost import metrics
import chess.engine
class TransportTests(unittest.TestCase):
    def test_bound_arithmetic(self):
        a={"kind":"BOUND","reported_cp":12,"bound":"lower"};b={"kind":"CP","cp":5}
        self.assertEqual(delta_interval(a,b),(7,math.inf))
        self.assertEqual(delta_interval(b,a),(-math.inf,-7))
        self.assertEqual(distance(0,(7,math.inf)),7)
        self.assertEqual(distance(8,(7,math.inf)),0)
        self.assertIsNone(interval({"kind":"BOUND","reported_cp":None,"bound":"upper"}))
        self.assertIsNone(interval({"kind":"MATE"}))
    def test_score_message_bounds(self):
        info={"score":chess.engine.PovScore(chess.engine.Cp(12),chess.WHITE),"nodes":10,"depth":8,"pv":[chess.Move.from_uci("e2e4")]}
        old=score_receipt({**info,"lowerbound":True},chess.BLACK)
        new=score_receipt(info,chess.BLACK)
        self.assertEqual((old["bound"],old["reported_cp"]),("upper",-12))
        self.assertEqual((new["bound"],new["cp"]),("none",-12))
        row={"group":"g","target_cp":None,"interval":[None,None],"predictions":{"ZERO":0.}}
        self.assertEqual(summarize([row])["vacuous_interval_n"],1)
        self.assertEqual(summarize([row])["censored_n"],0)
    def test_order_and_noncommuting(self):
        b=chess.Board()
        r=contrast(b,["g1f3","b1c3"])
        self.assertGreater(r["full_fen_count"],0)
        self.assertTrue(all(x["paths"][0]["uci"]!=x["paths"][1]["uci"] for x in r["common"] if x["fen4_equal"]))
        z=contrast(b,["g1f3","g1h3"])
        self.assertEqual(z["reconvergence_count"],0)
        self.assertTrue(any("ILLEGAL_NEXT" in x["status"] for x in z["common"]))
    def test_reply_penalty(self):
        def row(u,v):return {"reply":u,"score":{"kind":"CP","cp":v}}
        a=[row("r",10),row("s",0)];b=[row("r",6),row("t",4)]
        z=metrics([a,b],{"r"});self.assertEqual(z["exact_penalties"],[10,2])
        self.assertEqual(z["exact_common_gap"],4);self.assertEqual(z["exact_full_gap"],-4)
        q=metrics([b,a],{"r"});self.assertEqual(q["exact_common_gap"],-4)
        self.assertEqual(q["exact_full_gap"],4);self.assertEqual(q["exact_penalties"],[2,10])
    def test_pawn_order_clock_difference(self):
        b=chess.Board()
        r=contrast(b,["g1f3","a2a3"])
        self.assertGreater(r["reconvergence_count"],0)
        self.assertEqual(r["full_fen_count"],0)
if __name__=="__main__":unittest.main()
