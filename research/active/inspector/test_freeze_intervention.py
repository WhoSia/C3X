import os
import unittest
from pathlib import Path
import freeze_intervention as F


def run(best='e2e4', cp=20, nodes=1000, same=100, reads=100):
    return {'best': best, 'depths': {F.DEPTH: [best, ['cp', str(cp)], nodes]},
            'table': [{'median': 5, 'min': 0, 'max': 9}], 'counts': {'same': same, 'reads': reads, 'applied': 3}}


def cohort(**changed):
    out = []
    for i in range(60):
        r = {'case': str(i), 'family': i // 2, 'excluded': False, 'CLEAN': run()}
        for a in F.ARMS:
            r[a] = run()
        for a in F.BUMPS:
            r[a] = run(nodes=1001)
        r['LEAK'] = run(same=50)
        for a, f in changed.items():
            r[a] = f(i)
        out.append(r)
    return out


class FreezeInterventionTests(unittest.TestCase):
    def test_gates_pass_and_each_fails_alone(self):
        self.assertEqual([g['pass'] for g in F.gates(cohort()).values()], [True]*3)
        bad = {'G2': cohort(ZERO=lambda i: run(nodes=1000 + (i == 7))),
               'G3': cohort(LEAK=lambda i: run()),
               'G4': cohort(PLUS=lambda i: run())}
        for name, roots in bad.items():
            self.assertEqual([k for k, g in F.gates(roots).items() if not g['pass']], [name])
        self.assertFalse(F.gates(cohort(REFRESH=lambda i: run(same=90)))['G3']['pass'])

    def test_verdicts_separate_effect_from_null(self):
        null = F.analyze(cohort())['verdicts']
        self.assertEqual([null[h]['status'] for h in ('H1', 'H2', 'H3', 'H4')],
                         ['NOT_LARGER_THAN_MINIMAL', 'EQUIVALENT', 'EQUIVALENT', 'HOLD'])
        hit = F.analyze(cohort(REFRESH=lambda i: run('d2d4' if i % 2 else 'e2e4', nodes=2000)))['verdicts']
        self.assertEqual([hit[h]['status'] for h in ('H1', 'H2', 'H3')], ['SUPPORTED']*3)
        self.assertAlmostEqual(hit['H3']['mean'], 1)

    def test_effect_shared_with_permuted_doses_is_not_assignment(self):
        f = lambda i: run('d2d4' if i % 2 else 'e2e4')
        v = F.analyze(cohort(REFRESH=f, PERM1=f, PERM2=f, PERM3=f))['verdicts']
        self.assertEqual((v['H1']['status'], v['H2']['status']), ('SUPPORTED', 'EQUIVALENT'))

    def test_interval_resamples_families(self):
        one = F.interval([0., 1.]*10, [0]*20)
        self.assertEqual((one['low'], one['high'], one['families']), (.5, .5, 1))

    def test_parse_ignores_bounds(self):
        d = F.parse(['info depth 3 seldepth 4 multipv 1 score cp 12 nodes 50 pv e2e4 e7e5',
                     'info depth 3 seldepth 4 multipv 1 score cp 90 lowerbound nodes 60 pv d2d4'])
        self.assertEqual(d, {3: ['e2e4', ['cp', '12'], 50]})
        self.assertEqual([F.cp(['mate', '-3']), F.cp(['cp', '5000'])], [-1000, 1000])

    @unittest.skipUnless(os.environ.get('C3X_SF16_SRC'), 'C3X_SF16_SRC unset: HOLD')
    def test_edit_anchors_are_unique_in_pinned_source(self):
        for name, edits in F.EDITS.items():
            text = (Path(os.environ['C3X_SF16_SRC'])/name).read_text()
            for old, new in edits:
                self.assertEqual(text.count(old), 1, (name, old))
                text = text.replace(old, new)


if __name__ == '__main__':
    unittest.main()
