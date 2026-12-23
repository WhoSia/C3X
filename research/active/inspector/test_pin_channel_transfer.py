import unittest
import numpy as np
from pin_channel_transfer import Pair


class Transfer(unittest.TestCase):
    def test_swap_zero_single_all(self):
        class Net:
            def tail(self,fc,stack):
                return fc[:,0]**2
        p=Pair.__new__(Pair);p.net=Net();p.stack=0
        p.fc=np.array([3]);p.w=np.array([[1,2,3]])
        p.d=np.array([1,0,-1]);p.base=9
        self.assertEqual(p.apply([np.array([],dtype=int)])[0],0)
        self.assertEqual(p.alone().tolist(),[7,0,-9])
        self.assertEqual(p.apply([np.arange(3)])[0],-8)
        self.assertNotEqual(p.alone().sum(),-8)
