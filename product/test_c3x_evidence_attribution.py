import copy
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from c3x_evidence_attribution import detail, extend, load
from c3x_cli import main


def fixture():
    b=dict(case='a',split='test',static={'buckets':[3,3]},paths={'fc2_delta':7})
    x=dict(case='a',split='test',exact=dict(denominator=2,fc2_delta=7,coalitions=4,groups=[dict(group=i,numerator=14 if i==0 else 0,min_raw=7 if i==0 else 0,max_raw=7 if i==0 else 0) for i in range(15)]))
    s=dict(case='a',split='test',bucket=3,denominator=1,fc2_delta=7,coalitions=4,single=[3]+[0]*14,pairs=[dict(i=0,j=1,numerator=4)])
    return b,x,s


class AttributionTests(unittest.TestCase):
    def test_root_perspective(self):
        r=detail(*fixture())
        self.assertEqual(r['fc2_delta'],-7)
        self.assertEqual(r['shapley']['groups'][0]['numerator'],-14)
        self.assertEqual(r['shapley_taylor']['pairs'][0]['numerator'],-4)
    def test_cross_checks(self):
        for key,value in [('split','train'),('bucket',2),('fc2_delta',8),('coalitions',8),('denominator',0),('single',[0]*15)]:
            b,x,s=fixture();s[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):detail(b,x,s)
        b,x,s=fixture();x['exact']['groups'][0]['numerator']=13
        with self.assertRaisesRegex(ValueError,'SHAPLEY_SUM'):detail(b,x,s)
    def test_coverage_and_hold(self):
        b,x,s=fixture();report=dict(schema='c3x-archived-evidence-brief-v1',case='b')
        r=extend(report,[b,dict(case='b')],{'a':x},{'a':s})
        self.assertEqual(r['exact_attribution']['status'],'HOLD_NO_FIXED_HEAD_RECEIPT')
        self.assertNotIn('exact_attribution',report)
        with self.assertRaisesRegex(ValueError,'COVERAGE_JOIN'):extend(report,[b],{'a':x},{})
    def test_wrong_receipt_and_cli_partial_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'bad.zip';p.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA'):load(p,'exact')
            out=Path(tmp)/'out.json';stderr=io.StringIO()
            with patch('c3x_evidence_archive.load_archive',return_value=[]),patch('c3x_evidence_archive.query',return_value={}):
                self.assertEqual(main(['--output',str(out),'evidence','--archive',str(p),'--exact-archive',str(p),'--case','a'*8],stderr=stderr),1)
            self.assertIn('BOTH_RECEIPTS_REQUIRED',stderr.getvalue());self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
