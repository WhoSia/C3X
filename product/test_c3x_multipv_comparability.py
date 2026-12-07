import unittest
from c3x_multipv_comparability import gap,status
def report(d1,d2,b="none"):
    return {"best":"a","rows":[{"pv":["a"],"depth":d1,"kind":"cp","score":20,"bound":"none"},{"pv":["b"],"depth":d2,"kind":"cp","score":30,"bound":b}]}
class ComparabilityTests(unittest.TestCase):
    def test_mixed_depth_rejected(self):
        self.assertIsNone(gap(report(12,11),["a","b"]))
        self.assertIsNone(gap(report(12,12,"upper"),["a","b"]))
        self.assertEqual(gap(report(12,12),["a","b"]),-10)
        self.assertEqual(status(report(12,12),["a","b"]),"ORDER_INCONSISTENT")
if __name__=="__main__":unittest.main()
