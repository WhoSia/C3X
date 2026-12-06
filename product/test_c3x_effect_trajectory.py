import unittest
import chess
from c3x_effect_trajectory import measure, trajectory, recurring_effects, direction

class EffectTrajectoryTests(unittest.TestCase):
    def test_color_relative_mirror(self):
        b=chess.Board()
        for u in ["e2e4","c7c5","g1f3","d7d6"]:
            b.push_uci(u)
        self.assertEqual(measure(b,b.turn),measure(b.mirror(),not b.turn))

    def test_turn_parity_and_short_line(self):
        b=chess.Board()
        u=["e2e4","e7e5","g1f3","b8c6","f1b5","a7a6","b5a4","g8f6"]
        t=trajectory(b,u)
        self.assertTrue(t["complete"])
        self.assertEqual([x["ply"] for x in t["checkpoints"]],[0,2,4,6,8])
        short=trajectory(b,u[:5])
        self.assertFalse(short["complete"])
        self.assertFalse(any(e["final_two_observed"] for e in short["effects"]))
        self.assertEqual(b.fen(),chess.STARTING_FEN)
        with self.assertRaises(ValueError):
            trajectory(b,["e2e5"])

    def test_material_and_threshold(self):
        b=chess.Board()
        u=["e2e4","d7d5","e4d5","g8f6","g1f3","b8c6","f1e2","e7e6"]
        t=trajectory(b,u)
        e=next(e for e in t["effects"] if e["metric"]=="material_balance" and e["direction"]==1)
        self.assertEqual(e["first_ply"],4)
        self.assertTrue(e["final_two_observed"])
        self.assertEqual(direction(2,"own.nonpawn_destinations"),0)
        self.assertEqual(direction(-3,"own.nonpawn_destinations"),-1)

    def test_recurrence_requires_distinct_complete_paths(self):
        e={"metric":"own.center_attacks","direction":1,"first_ply":4,"final_two_observed":True}
        def p(reply,complete=True):
            return {"reply":reply,"trajectory":{"complete":complete,"effects":[e]}}
        self.assertEqual(recurring_effects([p("a"),p("b",False)])["recurring"],[])
        r=recurring_effects([p("a"),p("b")])
        self.assertEqual(r["recurring"][0]["support"],2)
        with self.assertRaises(ValueError):
            recurring_effects([p("a"),p("a")])

if __name__=="__main__":
    unittest.main()
