import unittest
from fractions import Fraction
from r71_shared_portfolio import GOALS, certified, capacity, select, objective


def cap(n, eligible, hits):
    return {'enumerated':n,'eligible':eligible,'hits':dict(zip(GOALS,hits))}


class SharedPortfolioTest(unittest.TestCase):
    def test_terminal_is_not_a_certificate(self):
        self.assertFalse(certified(cap(0,0,[0,0,0]),'central'))
        self.assertFalse(certified(cap(2,1,[0,0,0]),'central'))
        self.assertTrue(certified(cap(2,2,[0,1,2]),'central'))
        self.assertEqual(capacity(cap(2,0,[0,0,0]),'central'),Fraction(1))

    def test_shared_goal_cover(self):
        caps={'a':cap(4,4,[0,4,4]),'b':cap(4,4,[4,0,0]),'c':cap(4,4,[4,4,4])}
        q=select(['c','b','a'],['c','b'],caps)
        self.assertEqual(q['joint_geometry'],('a','b'))
        self.assertEqual(q['joint_hybrid'],('b','c'))
        self.assertEqual(objective(q['joint_geometry'],caps)[0],-3)

    def test_tie_and_single(self):
        caps={k:cap(2,2,[1,1,1]) for k in ('a','b','c')}
        self.assertEqual(select(list(caps),['c','b'],caps)['joint_geometry'],('a','b'))
        self.assertEqual(select(['a'],['a'],{'a':caps['a']})['joint_hybrid'],('a',))

    def test_invalid_rank(self):
        with self.assertRaises(ValueError):
            select(['a','b'],['a','a'],{k:cap(1,1,[0,0,0]) for k in ('a','b')})


if __name__=='__main__':
    unittest.main()
