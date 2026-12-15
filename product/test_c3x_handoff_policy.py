import unittest
from itertools import product
from c3x_recursive_policy_bounds import Branch, Leaf
from c3x_handoff_policy import Handoff, handoff_bounds


class HandoffTests(unittest.TestCase):
    def test_shared_unknown_cancels(self):
        t = Handoff('a', {'a': .5, 'b': .5}, {})
        r = handoff_bounds(t, 0)
        self.assertEqual(r['senior']['unknown_mass'], 1)
        self.assertEqual(r['mixed_minus_senior'], {'lower': 0., 'upper': 0.})
        self.assertEqual(handoff_bounds(t, 1)['mixed_minus_senior'], {'lower': -.5, 'upper': .5})

    def test_sharp_bounds_enumerate_completions(self):
        def tree(x, y, z):
            return Branch({'r': .75, 's': .25}, {
                'r': Handoff('a', {'a': .5, 'b': .5}, {'a': Leaf(x), 'b': Leaf(y)}),
                's': Handoff('a', {'a': .25, 'b': .75}, {'a': Leaf(True), 'b': Leaf(z)})})
        for rate in (0, .25, .5, .75, 1):
            bounds = handoff_bounds(tree(None, None, None), rate)['mixed_minus_senior']
            outcomes = [handoff_bounds(tree(*bits), rate)['mixed_minus_senior']['lower']
                        for bits in product((False, True), repeat=3)]
            self.assertAlmostEqual(bounds['lower'], min(outcomes))
            self.assertAlmostEqual(bounds['upper'], max(outcomes))

    def test_repeated_handoff_can_be_nonmonotone(self):
        t = Handoff('a', {'a': 0., 'b': 1.}, {
            'a': Handoff('a', {'a': 0., 'b': 1.}, {'a': Leaf(False), 'b': Leaf(True)}),
            'b': Leaf(False)})
        for rate in (0, .25, .5, .75, 1):
            r = handoff_bounds(t, rate)
            self.assertAlmostEqual(r['mixed']['lower'], rate*(1-rate))
            self.assertEqual(r['mixed']['lower'], r['mixed']['upper'])

    def test_rounding_drift_is_not_inverted_interval(self):
        t = Handoff('a', {'a': .5, 'b': .5000005}, {'a': Leaf(True), 'b': Leaf(True)})
        r = handoff_bounds(t, 1)
        self.assertAlmostEqual(r['mixed']['lower'], 1.)
        self.assertLessEqual(r['mixed']['lower'], r['mixed']['upper'])
        self.assertAlmostEqual(r['mixed_minus_senior']['lower'], 0.)

    def test_scope_and_limits(self):
        for t in (Handoff('x', {'a': 1.}, {}), Handoff('a', {'a': .8}, {}),
                  Branch({'a': 1.}, {'b': Leaf(True)}), Leaf(1)):
            with self.assertRaises(ValueError):
                handoff_bounds(t, .5)
        for rate in (-1, 1.1, float('nan'), True):
            with self.assertRaises(ValueError):
                handoff_bounds(Leaf(True), rate)
        with self.assertRaises(ValueError):
            handoff_bounds(Branch({'a': 1.}, {}), .5, max_nodes=1)


if __name__ == '__main__':
    unittest.main()
