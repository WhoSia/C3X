import unittest
import chess
from c3x_legal_affordances import reply_affordances,move_events,event_profile,victim_square

class LegalAffordanceTests(unittest.TestCase):
    def test_all_replies_and_legal_witnesses(self):
        b=chess.Board();a=chess.Move.from_uci("e2e4")
        r=reply_affordances(b,a)
        child=b.copy();child.push(a)
        self.assertEqual(set(r["replies"]),{m.uci() for m in child.legal_moves})
        for u,row in r["replies"].items():
            after=child.copy();after.push_uci(u)
            for event,moves in row["witnesses"].items():
                for v in moves:self.assertIn(event,move_events(after,chess.Move.from_uci(v),chess.Move.from_uci(u).to_square))
        self.assertEqual(b.fen(),chess.STARTING_FEN)
    def test_strict_recapture_en_passant(self):
        b=chess.Board()
        for u in ["e2e4","a7a6","e4e5","d7d5"]:b.push_uci(u)
        m=chess.Move.from_uci("e5d6")
        self.assertEqual(victim_square(b,m),chess.D5)
        self.assertIn("strict_recapture",move_events(b,m,chess.D5))
        self.assertNotIn("strict_recapture",move_events(b,m,chess.D6))
    def test_terminal_candidate_and_mass(self):
        b=chess.Board()
        for u in ["f2f3","e7e5","g2g4"]:b.push_uci(u)
        r=reply_affordances(b,chess.Move.from_uci("d8h4"))
        self.assertTrue(r["terminal_candidate"])
        self.assertEqual(event_profile(r,"check")["status"],"TERMINAL_CANDIDATE")
        r=reply_affordances(chess.Board(),chess.Move.from_uci("e2e4"))
        p={u:1/len(r["replies"]) for u in r["replies"]}
        self.assertAlmostEqual(sum(event_profile(r,"capture",p)["mass"].values()),1)
        with self.assertRaises(ValueError):event_profile(r,"capture",{"bad":1})
if __name__=="__main__":unittest.main()
