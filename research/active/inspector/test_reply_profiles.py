import copy
import unittest
from reply_profiles import profile


def fixture():
    a=['a8a7','a8a6','h8h7']; b=['a8a5','h8h7','h8h6']
    return dict(case='x',family='f',split='test',fen='r3k2r/8/8/8/8/8/4P3/4K3 w - - 0 1',pair=['e2e3','e2e4'],facts=[dict(uci=u,actor='P',victim='.',victim_square=u[2:4],replies=v,reply_count=len(v)) for u,v in zip(('e2e3','e2e4'),(a,b))],reply_a_only=sorted(set(a)-set(b)),reply_b_only=sorted(set(b)-set(a)),search=dict(observed=[dict(pv_uci=['a8a7']),dict(pv_uci=['h8h7'])]))


class ReplyTests(unittest.TestCase):
    def test_decomposition_and_reversal(self):
        r=fixture();a=profile(r)
        self.assertEqual(a['parts'],dict(net=0,between_types=0,between_actors=2,within_actor=2))
        self.assertEqual([v['exclusive'] for v in a['first_reply']],[True,False])
        r['pair'].reverse();r['facts'].reverse();r['search']['observed'].reverse();r['reply_a_only'],r['reply_b_only']=r['reply_b_only'],r['reply_a_only']
        b=profile(r);self.assertEqual(a['parts'],b['parts']);self.assertEqual(a['type_delta'],{k:-v for k,v in b['type_delta'].items()})
    def test_tampering(self):
        r=fixture();r['facts'][0]['reply_count']=4
        with self.assertRaisesRegex(ValueError,'COUNT'):profile(r)
        r=fixture();r['facts'][0]['replies'][0]='e2e3'
        with self.assertRaisesRegex(ValueError,'REPLY_ACTOR'):profile(r)
        r=fixture();r['search']['observed'][0]['pv_uci']=['a8a1']
        with self.assertRaisesRegex(ValueError,'PV_FIRST_REPLY'):profile(r)

if __name__=='__main__':unittest.main()
