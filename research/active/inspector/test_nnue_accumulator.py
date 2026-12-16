import unittest
from types import SimpleNamespace
import numpy as np
from nnue_accumulator import AccumulatorModel, readout, audit_edge


class AccumulatorTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(621)
        self.bias = self.rng.integers(-32768,32768,1536,dtype=np.int16)
        self.w = self.rng.integers(-32768,32768,(80,1536),dtype=np.int16)
        self.p = self.rng.integers(-2**31,2**31,(80,8),dtype=np.int32)
        self.model=AccumulatorModel(self.bias,self.w,self.p)

    def test_random_feature_updates_all_lanes(self):
        s=self.model.refresh(range(32))
        for i in range(400):
            active=list(map(int,self.rng.choice(80,size=int(self.rng.integers(2,33)),replace=False)))
            previous=s
            s,e=self.model.advance(s,active,own_king_moved=i%7==0)
            full=self.model.refresh(active)
            np.testing.assert_array_equal(s.lanes,full.lanes)
            np.testing.assert_array_equal(s.psqt,full.psqt)
            self.assertEqual(set(e['removed']),set(previous.active)-set(active))
            self.assertEqual(set(e['added']),set(active)-set(previous.active))
            self.assertEqual(e['mode'],'KING_REFRESH' if i%7==0 else 'FEATURE_DELTA')

    def test_signed_lane_wrap_and_undo(self):
        a=self.model.refresh([0]); b,_=self.model.advance(a,[0,1]); c,_=self.model.advance(b,[0])
        np.testing.assert_array_equal(a.lanes,c.lanes)
        np.testing.assert_array_equal(a.psqt,c.psqt)
        expected=(self.bias.astype(np.int64)+self.w[0].astype(np.int64)+self.w[1].astype(np.int64)).astype(np.int16)
        np.testing.assert_array_equal(b.lanes,expected)
        self.assertFalse(b.lanes.flags.writeable)

    def test_readout_order_and_truncation(self):
        m=AccumulatorModel(np.zeros(1536,dtype=np.int16),np.full((2,1536),127,dtype=np.int16),np.array([[3]*8,[8]*8],dtype=np.int32))
        a=m.refresh([0]);b=m.refresh([1]);r=readout(a,b,0)
        self.assertEqual(r['transform'],[126]*1536)
        self.assertEqual(r['psqt'],-2)
        self.assertEqual(readout(b,a,0)['psqt'],2)

    def test_model_and_input_identity(self):
        with self.assertRaises(ValueError): self.model.refresh([0,0])
        with self.assertRaises(ValueError): self.model.refresh([-1])
        with self.assertRaises(ValueError): self.model.refresh([True])
        other=AccumulatorModel(self.bias,self.w,self.p)
        with self.assertRaises(ValueError): self.model.advance(other.refresh([0]),[0])

    def test_edge_refresh_is_perspective_specific(self):
        m=AccumulatorModel(np.zeros(1536,dtype=np.int16),self.w,np.zeros((80,8),dtype=np.int32))
        root=SimpleNamespace(b='Kk'+'.'*62,turn=1)
        child=SimpleNamespace(b='.kK'+'.'*61,turn=-1)
        def indices(b,side): return [0,1] if b is root else ([2,3] if side==1 else [1,3])
        r,e=audit_edge(m,root,child,indices)
        self.assertEqual(e['1']['mode'],'KING_REFRESH')
        self.assertEqual(e['-1']['mode'],'FEATURE_DELTA')
        self.assertEqual(r,readout(m.refresh([1,3]),m.refresh([2,3]),0))


if __name__=='__main__': unittest.main()
