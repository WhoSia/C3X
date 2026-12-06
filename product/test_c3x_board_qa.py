import unittest
import chess
from c3x_board_qa import answer,examples,verify,reconstruct

class BoardQATests(unittest.TestCase):
    def test_future_state_and_all_stages(self):
        b=chess.Board();pv=["e2e4","e7e5","g1f3","b8c6"]
        self.assertEqual(answer(b,pv,{"kind":"piece_at","square":"f3"}),"N")
        self.assertIsNone(answer(b,pv,{"kind":"piece_at","square":"g1"}))
        self.assertEqual({r["stage"] for r in examples(b,pv)},
                         {"STATIC_CURRENT","DYNAMIC_CURRENT","STATIC_FUTURE","DYNAMIC_FUTURE"})
        self.assertEqual(b.fen(),chess.STARTING_FEN)
    def test_legal_set_not_pseudolegal(self):
        b=chess.Board("4r1k1/8/8/8/8/8/4R3/4K3 w - - 0 1")
        q={"kind":"legal_moves_from","square":"e2"}
        moves=answer(b,[],q)
        self.assertIn("e2e8",moves)
        self.assertNotIn("e2d2",moves)
        ex={"prefix":[],"query":q}
        self.assertTrue(verify(b,ex,list(reversed(moves)))["correct"])
        self.assertFalse(verify(b,ex,moves+["e2d2"])["correct"])
        self.assertFalse(verify(b,ex,moves+moves)["correct"])
    def test_reject_bad_history_and_unknown_query(self):
        for pv in (["e2e5"],["0000"]):
            with self.assertRaises(ValueError):reconstruct(chess.Board(),pv)
        with self.assertRaises(ValueError):answer(chess.Board(),[],{"kind":"best_strategy"})
if __name__=="__main__":unittest.main()
