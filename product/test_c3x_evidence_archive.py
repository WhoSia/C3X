import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from c3x_cli import main
from c3x_evidence_archive import brief, load_archive, query


def fixture():
    return dict(case='1'*64, split='test', fen='fixture', pair=['g1g5','f4g5'],
        same_capture=True, pawn_rook=True,
        facts=[dict(uci='g1g5',actor='R',victim='p',victim_square='g5',reply_count=1,replies=['f8f6'],recaptures=[]),
               dict(uci='f4g5',actor='P',victim='p',victim_square='g5',reply_count=2,replies=['f8f6','f8f1'],recaptures=[])],
        reply_a_only=[], reply_b_only=['f8f1'], static_status='VERIFIED',
        static=dict(activation2=[3],head2=[-4],bias2=0,skip2=2,positional_delta2=1,psqt_delta=3,buckets=[1,2]),
        mover_positional_delta2=-1,mover_psqt_delta=-3,
        search=dict(comparable=True,delta_mover_cp=134,observed=[dict(kind='CP',cp=134,depth=11),dict(kind='CP',cp=0,depth=11)]))


class EvidenceTests(unittest.TestCase):
    def test_preserve_units_and_contrary_evidence(self):
        r=brief(fixture())
        self.assertEqual(r['neural']['positional_raw_x2'],-1)
        self.assertEqual(r['proxy_relation'],'DISAGREEMENT')
        self.assertEqual(r['search']['delta_mover_cp'],134)
        self.assertFalse(r['provenance']['causal_bridge_validated'])
        self.assertIn('not cp',' '.join(r['observations']))

    def test_mixed_depth_and_missing(self):
        r=fixture();r['search']['observed'][0]['depth']=12
        with self.assertRaisesRegex(ValueError,'EVIDENCE_SEARCH_SCOPE'): brief(r)
        r['search']['comparable']=False;r['static_status']='HOLD_MISSING'
        v=brief(r)
        self.assertIsNone(v['search']['delta_mover_cp'])
        self.assertEqual(v['proxy_relation'],'HOLD_MISSING_COMPARISON')

    def test_tamper_and_query(self):
        r=fixture();r['reply_b_only']=[]
        with self.assertRaisesRegex(ValueError,'EVIDENCE_REPLY_DIFF'):brief(r)
        r=fixture();s=copy.deepcopy(r);s['case']='1'*63+'2'
        with self.assertRaisesRegex(ValueError,'EVIDENCE_CASE_NOT_UNIQUE'):query([r,s],case='1'*8)
        self.assertEqual(query([r,s],kind='pawn-rook',offset=1,limit=1)['cases'][0]['case'],s['case'])
        with self.assertRaisesRegex(ValueError,'EVIDENCE_QUERY'):query([r],limit=0)
        with self.assertRaisesRegex(ValueError,'EVIDENCE_CASE_FILTER'):query([r],case=r['case'],kind='pawn-rook')

    def test_wrong_archive_and_cli_without_engine(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'bad.zip';path.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError,'EVIDENCE_ARCHIVE_SHA'):load_archive(path)
            out,err=io.StringIO(),io.StringIO()
            dest=Path(d)/'report.json'
            args=['--output',str(dest),'evidence','--archive',str(path),'--case','1'*8]
            def no_engine(_):raise AssertionError('unexpected engine factory')
            self.assertEqual(main(args,factory=no_engine,stdout=out,stderr=err),1)
            self.assertFalse(dest.exists())
            with patch('c3x_evidence_archive.load_archive',return_value=[fixture()]):
                self.assertEqual(main(args,factory=no_engine,stdout=out,stderr=err),0)
                self.assertEqual(json.loads(dest.read_text())['pair'],['g1g5','f4g5'])
                self.assertEqual(main(args,factory=no_engine,stdout=out,stderr=err),1)

if __name__=='__main__':unittest.main()
