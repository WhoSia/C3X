import copy
import unittest
from nnue_eval_explainer import explain, markdown, NETWORK
from nnue_outer_eval import SOURCE, evaluate
from test_nnue_eval_contrast import inputs


def fixture(schema='c3x-sf16-outer-pair-v2'):
    rows=[]
    for move,x in [('d2d4',inputs(optimism=100,rule50=80)),('g1f3',inputs(optimism=100))]:
        rows.append({'move_uci':move,'side_to_move':'black','inputs':x,
                     'capture':{'eval_source':'FRESH','pv_idx':0,'root_depth':14,'rule50':x['rule50']},
                     'observed_final_internal_value':evaluate(use_nnue=True,**x)['final_internal_value']})
    return {'schema':schema,'source_commit':SOURCE,'network_sha256':NETWORK,
            'engine_sha256':'a'*64,'side_to_move':'black','candidates':rows}


class ExplainerTests(unittest.TestCase):
    def test_matches_and_labels(self):
        r=explain(fixture())
        self.assertEqual(r['status'],'SUPPLIED_RECEIPT_ARITHMETIC_MATCH')
        self.assertEqual(r['contrast']['gap'],
                         r['contrast']['endpoints'][0]['final_internal_value']-r['contrast']['endpoints'][1]['final_internal_value'])
        self.assertEqual(r['contrast']['groups']['optimism']['numerator'],0)
        self.assertEqual(r['native_trace_authentication'],'UNVERIFIED')
        text=markdown(r)
        self.assertIn('| Rule50 |',text)
        self.assertNotIn('| Optimism |',text)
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

    # Provenance gates (receipt v2; Claude audit 2026-12-17 P1).
    def test_v1_receipt_is_untagged_hold(self):
        x=fixture('c3x-sf16-outer-pair-v1')
        for r in x['candidates']: del r['capture']
        self.assertEqual(explain(x)['reason'],'OUTER_RECEIPT_V1_UNTAGGED_SOURCE')

    def test_non_fresh_source_holds(self):
        for source in ('TT','NULL_NEGATION','EXCLUDED_REUSE'):
            x=fixture();x['candidates'][1]['capture']['eval_source']=source
            r=explain(x)
            self.assertEqual(r['reason'],'EVAL_SOURCE_NOT_FRESH')
            self.assertEqual(r['eval_source'],['FRESH',source])
            self.assertNotIn('contrast',r)

    def test_schedule_mismatch_holds(self):
        for k in ('pv_idx','root_depth'):
            x=fixture();x['candidates'][0]['capture'][k]+=1
            self.assertEqual(explain(x)['reason'],'CAPTURE_SCHEDULE_MISMATCH')

    def test_optimism_is_never_allocated(self):
        x=fixture();row=x['candidates'][1];row['inputs']['optimism']=0
        row['observed_final_internal_value']=evaluate(use_nnue=True,**row['inputs'])['final_internal_value']
        self.assertEqual(explain(x)['reason'],'OPTIMISM_SCHEDULE_MISMATCH')

    def test_malformed_capture_rejected(self):
        bad=[('eval_source','CACHED'),('pv_idx',-1),('root_depth',0),('rule50',5),('pv_idx',True)]
        for k,v in bad:
            x=fixture();x['candidates'][0]['capture'][k]=v
            with self.assertRaises(ValueError): explain(x)
        x=fixture();del x['candidates'][0]['capture']
        with self.assertRaises(ValueError): explain(x)


if __name__=='__main__': unittest.main()
