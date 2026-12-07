import unittest
import numpy as np
from c3x_conditional_alignment import fit,exchange_delta,eligible_pair

class AlignmentTests(unittest.TestCase):
    def test_train_only_coordinate(self):
        rng=np.random.default_rng(5)
        x=rng.normal(size=(80,6))
        h=rng.normal(size=(80,32))*.01
        h[:,7]=x[:,2];h[:,8]=x[:,3]
        h[:,9]=x[:,0]
        y=20*x[:,2]-5*x[:,3]+2*x[:,0]
        r=fit(x,h,y,2)
        self.assertEqual(r["rank"][0],7)
        self.assertGreater(r["coefficient_raw_per_unit"],18)
    def test_exchange_and_matching(self):
        a=[10]*32;b=a.copy();b[1]=20
        self.assertEqual(exchange_delta(a,b,[2]*32,[1]),20)
        with self.assertRaises(ValueError):exchange_delta(a,b,[2]*32,[1,1])
        x={"case":"a","family":"one","bucket":2,"turn":1,"features":[0,20,30,25,0,10]}
        y={**x,"case":"b","family":"two","features":[0,22,35,27,0,10]}
        self.assertTrue(eligible_pair(x,y,2,2))
        self.assertFalse(eligible_pair(x,y,2,0))
        self.assertFalse(eligible_pair(x,{**y,"family":"one"},2,2))
if __name__=="__main__":unittest.main()
