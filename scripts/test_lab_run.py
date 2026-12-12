import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import lab_run


class LabRunTests(unittest.TestCase):
    def test_missing_and_tampered_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);bad=root/'bad.zip';bad.write_bytes(b'wrong')
            out=root/'out';r=lab_run.run(root,{'b':bad},out)
            self.assertEqual({s['stage']:s['status'] for s in r['stages']}, {'arithmetic':'FAILED_INPUT','fc1':'FAILED_INPUT','group_cv':'FAILED_INPUT','reply_profiles':'HOLD_INPUT'})
            self.assertEqual(r['inputs']['b']['status'],'FAILED_SHA')
            self.assertEqual(r['inputs']['c']['status'],'HOLD_MISSING')
            with self.assertRaises(FileExistsError):lab_run.run(root,{},out)
            r=lab_run.run(root,{},root/'missing')
            self.assertTrue(all(s['status']=='HOLD_INPUT' for s in r['stages']))

    def test_isolation_and_output_contract(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/lab_run.BASE;src.mkdir(parents=True)
            data=root/'input';data.write_bytes(b'input')
            stage=lambda n: (n,n+'.py',('b',),(n+'.py',),'expected')
            (src/'good.py').write_text("import sys,pathlib\npathlib.Path(sys.argv[-1]).write_text('{\"schema\":\"expected\"}')\n")
            (src/'bad.py').write_text('raise SystemExit(3)\n')
            (src/'wrong.py').write_text("import sys,pathlib\npathlib.Path(sys.argv[-1]).write_text('{}')\n")
            (src/'slow.py').write_text('import time\ntime.sleep(10)\n')
            stages=tuple(map(stage,('bad','wrong','slow','good','absent')))
            real_run=subprocess.run
            def process(cmd, **kw):
                if Path(cmd[1]).name=='slow.py':raise subprocess.TimeoutExpired(cmd,kw['timeout'])
                return real_run(cmd,**kw)
            with patch.object(lab_run,'LOCKS',{'b':hashlib.sha256(b'input').hexdigest()}),patch.object(lab_run,'STAGES',stages),patch.object(lab_run.subprocess,'run',side_effect=process):
                r=lab_run.run(root,{'b':data},root/'out',30)
            self.assertEqual([s['status'] for s in r['stages']],['FAILED_EXECUTION','FAILED_RESULT','FAILED_TIMEOUT','EXECUTED','HOLD_SOURCE'])
            self.assertEqual(r['stages'][3]['result_sha256'],lab_run.sha(root/'out/good.json'))
            self.assertEqual(r['native_search'],'NOT_RUN')

if __name__=='__main__':unittest.main()
