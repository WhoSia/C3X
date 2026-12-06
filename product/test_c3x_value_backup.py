import unittest
from c3x_value_backup import Value,UNKNOWN,backup,preference,score_interval,reply_tree

def s(cp,bound="none",mate=None):return {"cp":cp,"bound":bound,"mate":mate}

class ValueBackupTests(unittest.TestCase):
    def test_minimax_and_missing(self):
        vs=[Value(.3,.4),Value(.6,.8)]
        self.assertEqual(backup(vs,maximize=False),Value(.3,.4))
        self.assertEqual(backup(vs,maximize=True),Value(.6,.8))
        self.assertEqual(backup(vs,maximize=False,missing=1),Value(0,.4))
        self.assertEqual(backup(vs,maximize=True,missing=1),Value(.6,1))
    def test_bounds_and_mate(self):
        x=score_interval(s(40),30)
        self.assertEqual(score_interval(s(40,"lower"),30),Value(x.lower,1))
        self.assertEqual(score_interval(s(40,"upper"),30),Value(0,x.upper))
        self.assertEqual(score_interval(s(None,mate=3),30),UNKNOWN)
    def test_reply_tree_scope(self):
        t=reply_tree({"a":s(-300),"b":s(300)},["a","b","c"],40)
        self.assertEqual(t["with_unsearched"]["lower"],0)
        self.assertIn("b",t["inferior_observed_replies"])
        self.assertEqual(preference(Value(.7,.8),Value(.1,.3))["status"],"A_AHEAD")
        self.assertEqual(preference(Value(0,.8),Value(0,.3))["status"],"UNRESOLVED")
        with self.assertRaises(ValueError):reply_tree({"x":s(0)},["a"],40)
if __name__=="__main__":unittest.main()
