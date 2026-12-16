import unittest
from concept_plan import compare_paths, compare_archived_row
from harness.c3x_rule_oracle import START


class PlanTests(unittest.TestCase):
    def test_transposition_has_different_exposure(self):
        a=['d2d4','d7d5','g1f3','g8f6']
        b=['g1f3','g8f6','d2d4','d7d5']
        r=compare_paths(START,a,b)
        x,y=r['aligned']
        self.assertEqual(x['B']['net'],y['B']['net'])
        self.assertGreater(x['B']['exposure'],y['B']['exposure'])
        self.assertLess(x['B']['first_gain_ply'],y['B']['first_gain_ply'])
        f,g=[v['final_fen'].split()[:4] for v in r['full_reports']]
        self.assertEqual(f,g)

    def test_unequal_prefix_censored(self):
        r=compare_paths(START,['d2d4','d7d5'],['g1f3'])
        self.assertEqual(r['common_plies'],1)
        self.assertTrue(r['unequal_length'])
        self.assertEqual(len(r['aligned'][0]['B']['trajectory']),2)
        self.assertEqual(r['observed_plies'],[2,1])

    def test_archive_contract(self):
        row={'case':'a','family':'f','split':'test','fen':START,'pair':['d2d4','g1f3'],
             'search':{'observed':[{'pv_uci':['d7d5']},{'pv_uci':['g8f6']}]}}
        self.assertEqual(compare_archived_row(row)['plan']['common_plies'],2)
        row['search']['observed'][0]['pv_uci']=None
        self.assertEqual(compare_archived_row(row)['status'],'MISSING_PV')
        row['search']['observed'][0]['pv_uci']=['d2d3']
        with self.assertRaises(ValueError): compare_archived_row(row)


if __name__=='__main__': unittest.main()
