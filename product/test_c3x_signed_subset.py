import random
import unittest
from itertools import combinations
from c3x_signed_subset import optimal_subset,ranking_error

class SignedSubsetTests(unittest.TestCase):
    def test_signed_cancellation_and_multiplicity(self):
        r=optimal_subset([3,3,-3,-3,0],2)
        self.assertEqual((r["error"],r["cooptimal_count"],r["indices"]),(0,4,[0,2]))
        self.assertEqual(optimal_subset([0,0],4)["cooptimal_count"],1)
        self.assertEqual(optimal_subset([3,-7],0)["error"],4)
    def test_against_exhaustive(self):
        rng=random.Random(20261207)
        for _ in range(300):
            values=[rng.randint(-8,8) for _ in range(rng.randint(1,12))]
            k=rng.randrange(len(values)+1)
            active=[i for i,v in enumerate(values) if v]
            rows=[(abs(sum(values)-sum(values[i] for i in s)),s)
                  for s in combinations(active,min(k,len(active)))]
            error,witness=min(rows)
            r=optimal_subset(values,k)
            self.assertEqual((r["error"],tuple(r["indices"])),(error,witness))
            self.assertEqual(r["cooptimal_count"],sum(e==error for e,_ in rows))
            self.assertLessEqual(error,ranking_error(values,values,k))
    def test_full_width_and_validation(self):
        r=optimal_subset([1]*16+[-1]*16,16)
        self.assertEqual(r["error"],0)
        self.assertEqual(r["cooptimal_count"],12870**2)
        with self.assertRaises(ValueError):optimal_subset([1]*33,1)
        with self.assertRaises(ValueError):optimal_subset([True],1)
if __name__=="__main__":unittest.main()
