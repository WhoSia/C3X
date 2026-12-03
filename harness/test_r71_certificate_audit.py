import unittest
from r71_certificate_audit import certificate_first,compare,summary
from r71_shared_portfolio import GOALS

def cap(hits,n=4,eligible=4):
    return {"enumerated":n,"eligible":eligible,"hits":dict(zip(GOALS,hits))}

class CertificateAudit(unittest.TestCase):
    def test_no_cert_preserves_engine(self):
        caps={v:cap([1,2,3]) for v in "abc"}
        self.assertEqual(set(certificate_first(list(caps),["c","b"],caps)),{"c","b"})
    def test_shared_certificate_cover(self):
        caps={"a":cap([0,4,4]),"b":cap([4,0,0]),"c":cap([4,4,4])}
        self.assertEqual(certificate_first(list(caps),["c","a"],caps),("a","b"))
    def test_terminal_not_certificate(self):
        caps={"a":cap([0,0,0],4,3),"b":cap([1,1,1]),"c":cap([1,1,1])}
        self.assertEqual(set(certificate_first(list(caps),["c","b"],caps)),{"c","b"})
    def test_noncert_strata(self):
        p={"case":"x","root":"r","first":"f","legal":["a","b","c"],"ranked":["b","c"],
           "capacities":{"a":cap([0,1,1]),"b":cap([1,1,1]),"c":cap([1,1,1])},
           "rows":{"a":{"goals":["mobility"],"nodes":1},"b":{"goals":list(GOALS),"nodes":2},"c":{"goals":list(GOALS),"nodes":3}}}
        s=summary([compare(p)])
        self.assertEqual(s["certificate"]["N"],1);self.assertEqual(s["no_certificate"]["N"],1)
        self.assertEqual(s["certificate"]["certificate_first"],1)
if __name__=="__main__":unittest.main()
