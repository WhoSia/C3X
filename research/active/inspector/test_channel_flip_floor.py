import unittest

import channel_flip_floor as K


def report(best='a', hit=True, dose=0, gap=20):
    row = lambda m, s: {'pv': [m], 'kind': 'cp', 'score': s, 'bound': 'none', 'depth': 12}
    other = 'b' if best == 'a' else 'a'
    return {'best': best, 'rows': [row(best, gap), row(other, 0)], 'shifts': [dose] if hit else []}


def cohort(flip=lambda i, arm, budget: False, hit=lambda i, d, arm: True, zero='a'):
    """80 synthetic roots, 2 per family; the first 5 are the sealed set."""
    rows, sealed = [], {'records': []}
    dose = {'joint': 600, 'full': 900, 'matched': 300}
    for i in range(80):
        arms = {'ZERO': 0, 'UP': 16, 'DOWN': -16}
        for a, v in dose.items():
            arms |= {a: v, 'NEG_' + a: -v, 'PERM_' + a: v + 7}
        directions = []
        for d in (0, 1):
            directions.append({a: {'dose': v, **{str(n): report('b' if flip(i, a, n) else zero if a == 'ZERO' else 'a', hit(i, d, a), v)
                                                  for n in K.BUDGETS}} for a, v in arms.items()})
        r = {'case': str(i), 'family': i // 2, 'pair': ['a', 'b'], 'dose': dose, 'base': {str(n): {**report(), 'shifts': []} for n in K.BUDGETS},
             'directions': directions}
        rows.append(r)
        if i < 5:
            old = lambda x: {'best': x['best'], 'rows': x['rows'], 'hits': [[0, s] for s in x['shifts']]}
            sealed['records'].append({'case': str(i), 'original': old(r['base']['40000']), 'directions': [
                {'candidate': 'ab'[d], 'arms': {'sham' if a == 'ZERO' else a: old(directions[d][a]['40000']) for a in ('ZERO',) + K.CHANNEL}} for d in (0, 1)]})
    return rows, sealed


def status(rows, sealed, arm='joint'):
    return {k: v['status'] for k, v in K.analyze(rows, sealed)['main'][arm].items()}


class ChannelFlipFloorTests(unittest.TestCase):
    def test_effect_beyond_every_control(self):
        rows, sealed = cohort(lambda i, a, n: a == 'joint' and i % 2 == 0)
        self.assertEqual(status(rows, sealed), {'FLOOR': 'ABOVE_FLOOR', 'STABLE': 'ABOVE_FLOOR', 'OWNER': 'SUPPORTED', 'SIGN': 'SUPPORTED'})
        self.assertEqual(status(rows, sealed, 'full'), {'FLOOR': 'NOT_ABOVE_FLOOR', 'STABLE': 'NOT_ABOVE_FLOOR', 'OWNER': 'EQUIVALENT', 'SIGN': 'EQUIVALENT'})

    def test_flips_shared_with_the_unit_dose_are_floor(self):
        rows, sealed = cohort(lambda i, a, n: a != 'ZERO' and i % 2 == 0)
        self.assertEqual(status(rows, sealed)['FLOOR'], 'NOT_ABOVE_FLOOR')
        self.assertEqual(K.analyze(rows, sealed)['historical']['joint'], {'p': 1.0, 'status': 'NOT_DISTINGUISHABLE'})

    def test_flips_shared_with_other_roots_doses_have_no_owner(self):
        rows, sealed = cohort(lambda i, a, n: ('joint' in a) and i % 2 == 0)
        self.assertEqual((status(rows, sealed)['FLOOR'], status(rows, sealed)['OWNER']), ('ABOVE_FLOOR', 'EQUIVALENT'))

    def test_flip_at_one_budget_only_is_not_stable(self):
        s = status(*cohort(lambda i, a, n: a == 'joint' and n == 40000 and i % 2 == 0))
        self.assertEqual((s['FLOOR'], s['STABLE']), ('ABOVE_FLOOR', 'NOT_ABOVE_FLOOR'))

    def test_each_gate_failure_holds(self):
        rows, sealed = cohort()
        sealed['records'][0]['directions'][0]['arms']['joint']['best'] = 'b'
        broken = {'G2': (rows, sealed), 'G4': cohort(hit=lambda i, d, a: not (i == 9 and a == 'full'))}
        rows, sealed = cohort()
        rows[9]['directions'][0]['ZERO']['40000']['best'] = 'b'
        broken['G3'] = rows, sealed
        for name, case in broken.items():
            out = K.analyze(*case)
            self.assertEqual([k for k, g in out['gates'].items() if not g['pass']], [name])
            self.assertEqual(status(*case)['FLOOR'], 'HOLD')
            self.assertEqual(out['historical']['full']['status'], 'HOLD')

    def test_unreached_directions_do_not_count(self):
        rows, sealed = cohort(hit=lambda i, d, a: d == 0)
        self.assertEqual(K.analyze(rows, sealed)['counts']['MAIN']['q40']['UP'], [0, 75])

    def test_exact_sign_flip(self):
        self.assertEqual(K.signflip([1, 1, 1, 0]), 1 / 8)
        self.assertEqual(K.signflip([.5, -.5]), 3 / 4)
        self.assertEqual(K.signflip([]), 1)

    def test_doses_mirror_directions_and_borrow_from_another_family(self):
        roots = [{'case': str(i), 'family': i // 2, 'dose': {'joint': 10 + i, 'full': 100 + i}} for i in range(6)]
        for r, (one, two) in zip(roots, K.doses(roots)):
            self.assertEqual({k: -v for k, v in one.items() if k not in ('UP', 'DOWN')}, {k: v for k, v in two.items() if k not in ('UP', 'DOWN')})
            self.assertEqual(one['NEG_joint'], -r['dose']['joint'])
            self.assertNotEqual((one['PERM_joint'] - 10) // 2, r['family'])


if __name__ == '__main__':
    unittest.main()
