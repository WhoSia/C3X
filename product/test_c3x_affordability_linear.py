import random
import unittest
from c3x_joint_portfolio import affordability,interval

def quadratic(scores,margin):
    rows={u:interval(r) for u,r in scores.items()}
    c=set();p=set()
    for u,(lo,hi) in rows.items():
        rivals=[v for v in rows if v!=u]
        if not rivals or max(rows[v][1] for v in rivals)-lo<=margin:c.add(u)
        if not rivals or max(rows[v][0] for v in rivals)-hi<=margin:p.add(u)
    return c,p

class AffordabilityParityTests(unittest.TestCase):
    def test_randomized_unknown_and_tied_maxima(self):
        rng=random.Random(20261207)
        for _ in range(1500):
            rows={}
            for i in range(rng.randint(1,80)):
                kind=rng.randrange(6)
                rows[str(i)]=None if kind==0 else {"cp":None if kind==1 else rng.choice((-100,-20,0,20,100)),
                    "mate":1 if kind==1 else None,"bound":("none","lower","upper","both")[max(0,kind-2)]}
            margin=rng.choice((0,10,20,100))
            self.assertEqual(affordability(rows,margin),quadratic(rows,margin))
    def test_single_and_tied_exclusion(self):
        s={"cp":100,"mate":None,"bound":"none"}
        self.assertEqual(affordability({"a":None},0),({"a"},{"a"}))
        self.assertEqual(affordability({"a":s,"b":s},0),({"a","b"},{"a","b"}))
if __name__=="__main__":unittest.main()
