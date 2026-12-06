import unittest
from unittest.mock import patch
import chess
from c3x_post_reply_probe import post_reply_probe

class PostReplyProbeTests(unittest.TestCase):
    def test_new_root_score_and_replay(self):
        b=chess.Board();a=chess.Move.from_uci("e2e4")
        child=b.copy(stack=True);child.push(a)
        r=chess.Move.from_uci("e7e5")
        fake=[{"pv":["g1f3","b8c6"],"cp":42,"mate":None,"bound":"none","depth":12}]
        with patch("c3x_post_reply_probe.search",return_value=(fake,40001)) as s:
            out=post_reply_probe(b,child,a,r,40000,None)
        self.assertEqual(s.call_args.args[1].turn,b.turn)
        self.assertEqual(len(s.call_args.args[1].move_stack),2)
        self.assertEqual(out["line"]["uci"],["e2e4","e7e5","g1f3","b8c6"])
        self.assertEqual(out["post_pair_score"]["cp"],42)
        self.assertEqual(out["engine_calls"],1)
        self.assertEqual(b.fen(),chess.STARTING_FEN)
    def test_terminal_pair_never_searches(self):
        b=chess.Board()
        b.push_uci("f2f3");b.push_uci("e7e5")
        a=chess.Move.from_uci("g2g4");child=b.copy();child.push(a)
        r=chess.Move.from_uci("d8h4")
        with patch("c3x_post_reply_probe.search") as s:
            out=post_reply_probe(b,child,a,r,40000,None)
        s.assert_not_called()
        self.assertEqual(out["terminal"]["result"],"0-1")
        self.assertIsNone(out["post_pair_score"])
        self.assertEqual(out["engine_calls"],0)
    def test_wrong_child_and_illegal_reply(self):
        b=chess.Board();a=chess.Move.from_uci("e2e4")
        with self.assertRaises(ValueError):
            post_reply_probe(b,b,a,chess.Move.from_uci("e7e5"),40000,None)
        child=b.copy();child.push(a)
        with self.assertRaises(ValueError):
            post_reply_probe(b,child,a,chess.Move.from_uci("e2e3"),40000,None)

if __name__=="__main__":unittest.main()
