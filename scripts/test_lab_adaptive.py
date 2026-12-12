import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import lab_run


class AdaptiveTests(unittest.TestCase):
    def test_selective_reuse_and_invalidation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/lab_run.BASE;src.mkdir(parents=True)
            source=src/'one.py';source.write_text("import sys,pathlib\npathlib.Path(sys.argv[-1]).write_text('{\"schema\":\"x\"}')\n")
            inp=root/'data';inp.write_bytes(b'data');stage=('one','one.py',('b',),('one.py',),'x')
            with patch.object(lab_run,'LOCKS',{'b':lab_run.sha(inp)}),patch.object(lab_run,'STAGES',(stage,)):
                first=root/'first';r=lab_run.run(root,{'b':inp},first);self.assertEqual(r['stages'][0]['status'],'EXECUTED')
                prior=lab_run.read_prior(first/'receipt.json',lab_run.sha(first/'receipt.json'))
                second=root/'second'
                with patch.object(lab_run.subprocess,'run',side_effect=AssertionError('unexpected rerun')):
                    r=lab_run.run(root,{'b':inp},second,prior=prior)
                self.assertEqual(r['stages'][0]['status'],'REUSED_HISTORICAL');self.assertEqual(lab_run.sha(second/'one.json'),lab_run.sha(first/'one.json'))
                chain=lab_run.read_prior(second/'receipt.json',lab_run.sha(second/'receipt.json'))
                with patch.object(lab_run.subprocess,'run',side_effect=AssertionError('unexpected rerun')):
                    r=lab_run.run(root,{'b':inp},root/'chain',prior=chain)
                self.assertEqual(r['stages'][0]['origin_receipt_sha256'],prior['digest'])
                (first/'one.json').write_text('{}');r=lab_run.run(root,{'b':inp},root/'repair',prior=prior)
                self.assertEqual(r['stages'][0]['status'],'EXECUTED');self.assertEqual(r['stages'][0]['selection_reason'],'PRIOR_RESULT_INVALID')
                source.write_text(source.read_text()+'\n# changed\n');r=lab_run.run(root,{'b':inp},root/'changed',prior=chain)
                self.assertEqual(r['stages'][0]['selection_reason'],'SOURCE_OR_CONTRACT_CHANGED')
                with self.assertRaisesRegex(ValueError,'PRIOR_RECEIPT_SHA'):lab_run.read_prior(first/'receipt.json','0'*64)
                inp.write_bytes(b'bad');r=lab_run.run(root,{'b':inp},root/'bad',prior=chain)
                self.assertEqual(r['stages'][0]['status'],'FAILED_INPUT')

if __name__=='__main__':unittest.main()
