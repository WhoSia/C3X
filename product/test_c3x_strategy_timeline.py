import unittest
import chess
from c3x_strategy_timeline import build,frames_from_uci,markdown,snapshot

def branch(b,seq,replies=()):
    return {"san":b.san(chess.Move.from_uci(seq[0])),"pv":frames_from_uci(b,seq),
            "replies":[{"frames":frames_from_uci(b,x)} for x in replies]}

class TimelineTests(unittest.TestCase):
    def test_single_candidate_no_foil(self):
        b=chess.Board("8/3r1p2/2R1pkp1/8/3r1P2/Q6P/5P2/6K1 w - - 3 51")
        p=build(b,[branch(b,["a3c3","d7d8","c6c4"])])
        self.assertIsNone(p["comparison"])
        self.assertIn("d4:r",p["roots"][0]["main"]["states"][0]["state"]["pins"][1])
        self.assertIn("절대 핀",markdown(p))
    def test_reconvergence(self):
        b=chess.Board()
        p=build(b,[branch(b,["g1f3","g8f6","b1c3"]),branch(b,["b1c3","g8f6","g1f3"])])
        self.assertEqual(p["comparison"]["fen4_reconvergence_plies"],[3])
        self.assertEqual(p["comparison"]["full_fen_equal_plies"],[3])
        self.assertEqual(p["comparison"]["differences"],[])
    def test_delayed_difference_and_equal_horizon(self):
        b=chess.Board()
        a=branch(b,["e2e4","d7d5","e4d5","d8d5"])
        c=branch(b,["d2d4","d7d5","g1f3","g8f6"])
        p=build(b,[a,c]);d=next(x for x in p["comparison"]["differences"] if x["concept"]=="material")
        self.assertEqual((d["first_ply"],d["last_ply"],d["end_equal"],d["unequal_suffix_from"]),(3,3,True,None))
        c=branch(b,["d2d4","d7d5","g1f3"])
        d=next(x for x in build(b,[a,c])["comparison"]["differences"] if x["concept"]=="material")
        self.assertEqual((d["first_ply"],d["unequal_suffix_from"]),(3,3))
    def test_reply_and_tamper(self):
        b=chess.Board();a=branch(b,["e2e4","e7e5","g1f3"],[["e2e4","c7c5","g1f3"]])
        p=build(b,[a]);self.assertEqual(p["roots"][0]["replies"][0]["continuation"],["Nf3"])
        a["pv"][1]["fen"]="false"
        with self.assertRaisesRegex(ValueError,"TIMELINE_FRAME"):build(b,[a])
    def test_passed_and_open(self):
        b=chess.Board("4k3/8/8/4P3/8/8/8/R3K3 w - - 0 1")
        s=snapshot(b,True);self.assertEqual(s["passed_pawns"][0],["e5"]);self.assertEqual(s["open_rooks"][0],["a1"])

if __name__=="__main__":unittest.main()
