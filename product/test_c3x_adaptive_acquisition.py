import unittest
from c3x_adaptive_acquisition import AcquisitionPolicy,acquire

def receipt(n,length,method,terminal=None):
    return {"line":{"uci":["e2e4","e7e5"]+["fixture"]*(length-2)},
            "nodes_requested":n,"reported_nodes":n+3,"engine_calls":1,
            "score_origin":method,"terminal":terminal}

class AcquisitionTests(unittest.TestCase):
    def test_no_retry_when_complete(self):
        r=acquire(AcquisitionPolicy(),lambda n:receipt(n,8,"first"),lambda n:self.fail("retry"))
        self.assertEqual(r["requested_nodes"],40000)
        self.assertEqual(r["requested_ceiling"],80000)
        self.assertTrue(r["complete"])
    def test_rescue_preserves_score_origin(self):
        r=acquire(AcquisitionPolicy(),lambda n:receipt(n,2,"first"),lambda n:receipt(n,8,"suffix"))
        self.assertEqual(r["method"],"post_pair")
        self.assertEqual(r["receipt"]["score_origin"],"suffix")
        self.assertEqual(r["requested_nodes"],80000)
        self.assertEqual(r["reported_nodes"],80006)
    def test_short_tie_and_terminal(self):
        r=acquire(AcquisitionPolicy(),lambda n:receipt(n,4,"first"),lambda n:receipt(n,4,"suffix"))
        self.assertEqual(r["method"],"forced")
        self.assertFalse(r["complete"])
        r=acquire(AcquisitionPolicy(),lambda n:receipt(n,2,"first",{"result":"1-0"}),lambda n:self.fail("retry"))
        self.assertEqual(len(r["attempts"]),1)
    def test_invalid_settings(self):
        for kw in ({"horizon":5},{"first_nodes":0},{"retry_nodes":True}):
            with self.assertRaises(ValueError):AcquisitionPolicy(**kw)

if __name__=="__main__":unittest.main()
