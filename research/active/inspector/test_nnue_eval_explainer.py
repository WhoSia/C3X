import copy
import unittest
from nnue_eval_explainer import explain, markdown, NETWORK
from nnue_outer_eval import SOURCE, evaluate
from test_nnue_eval_contrast import inputs


def fixture():
    rows=[]
    for move,x in [('d2d4',inputs(optimism=100,rule50=80)),('g1f3',inputs())]:
        rows.append({'move_uci':move,'side_to_move':'black','inputs':x,
                     'observed_final_internal_value':evaluate(use_nnue=True,**x)['final_internal_value']})
    return {'schema':'c3x-sf16-outer-pair-v1','source_commit':SOURCE,'network_sha256':NETWORK,
            'engine_sha256':'a'*64,'side_to_move':'black','candidates':rows}


class ExplainerTests(unittest.TestCase):
    def test_matches_and_labels(self):
        r=explain(fixture())
        self.assertEqual(r['contrast']['gap'],-36)
        self.assertEqual(r['native_trace_authentication'],'UNVERIFIED')
        text=markdown(r)
        self.assertIn('| Optimism | 29 | 22 ~ 36 |',text)
        self.assertIn('| Rule50 | -65 | -72 ~ -58 |',text)
        self.assertIn('UCI cp가 아니다',text)
        self.assertIn('두 표를 합산하지 않는다',text)

    def test_mismatch_holds_without_values(self):
        x=fixture();x['candidates'][0]['observed_final_internal_value']+=1
        r=explain(x)
        self.assertEqual(r['reason'],'OUTER_RECEIPT_VALUE_MISMATCH')
        self.assertNotIn('contrast',r)
        self.assertIn('보류',markdown(r))

    def test_reject_identity_and_perspective(self):
        for k,v in [('source_commit','bad'),('network_sha256','bad'),('engine_sha256','bad')]:
            x=fixture();x[k]=v
            with self.assertRaises(ValueError): explain(x)
        for k,v in [('move_uci','g1f3'),('side_to_move','white'),('observed_final_internal_value',True)]:
            x=fixture();x['candidates'][0][k]=v
            with self.assertRaises(ValueError): explain(x)

    def test_branch_hold(self):
        x=fixture();x['candidates'][0]['inputs']['psq']=2049
        self.assertEqual(explain(x)['reason'],'NNUE_ENDPOINT_REQUIRED')


if __name__=='__main__': unittest.main()
