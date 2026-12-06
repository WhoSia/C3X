import unittest
from c3x_recursive_policy_bounds import Leaf,Branch,tree_bounds

class RecursiveBoundsTests(unittest.TestCase):
    def test_two_levels_preserve_unknown_mass(self):
        b=Branch({"a":.6,"b":.4},{"a":Branch({"x":.5,"y":.5},{"x":Leaf(True)}),"b":Leaf(False)})
        r=tree_bounds(b)
        self.assertAlmostEqual(r["lower"],.3)
        self.assertAlmostEqual(r["upper"],.6)
        self.assertAlmostEqual(r["observed_absent_mass"],.4)
        self.assertAlmostEqual(r["unresolved_mass"],.3)
    def test_fully_expanded_and_short(self):
        b=Branch({"a":.25,"b":.75},{"a":Leaf(True),"b":Leaf(False)})
        self.assertEqual(tree_bounds(b)["lower"],.25)
        self.assertEqual(tree_bounds(b)["upper"],.25)
        self.assertEqual(tree_bounds(Leaf(None))["upper"],1)
    def test_reject_wrong_scope_and_limits(self):
        for b in (Branch({"a":1},{"b":Leaf(True)}),Branch({"a":.8},{}),Leaf(1)):
            with self.assertRaises(ValueError):tree_bounds(b)
        b=Branch({"a":1},{"a":Leaf(True)})
        with self.assertRaises(ValueError):tree_bounds(b,max_depth=0)
        with self.assertRaises(ValueError):tree_bounds(b,max_nodes=1)

if __name__=="__main__":unittest.main()
