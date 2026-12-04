import unittest,math
import chess
from c3x_037_r84_move_order import contrast,branch
from c3x_037_r82c_transport import delta_interval,distance,interval
class TransportTests(unittest.TestCase):
    def test_bound_arithmetic(self):
        a={"kind":"BOUND","reported_cp":12,"bound":"lower"};b={"kind":"CP","cp":5}
        self.assertEqual(delta_interval(a,b),(7,math.inf))
        self.assertEqual(delta_interval(b,a),(-math.inf,-7))
        self.assertEqual(distance(0,(7,math.inf)),7)
        self.assertEqual(distance(8,(7,math.inf)),0)
        self.assertIsNone(interval({"kind":"BOUND","reported_cp":None,"bound":"upper"}))
        self.assertIsNone(interval({"kind":"MATE"}))
    def test_order_and_noncommuting(self):
        b=chess.Board()
        r=contrast(b,["g1f3","b1c3"])
        self.assertGreater(r["full_fen_count"],0)
        self.assertTrue(all(x["paths"][0]["uci"]!=x["paths"][1]["uci"] for x in r["common"] if x["fen4_equal"]))
        z=contrast(b,["g1f3","g1h3"])
        self.assertEqual(z["reconvergence_count"],0)
        self.assertTrue(any("ILLEGAL_NEXT" in x["status"] for x in z["common"]))
    def test_pawn_order_clock_difference(self):
        b=chess.Board()
        r=contrast(b,["g1f3","a2a3"])
        self.assertGreater(r["reconvergence_count"],0)
        self.assertEqual(r["full_fen_count"],0)
if __name__=="__main__":unittest.main()
