import unittest
from dataclasses import replace
from harness.c3x_rule_oracle import Board, START, legal, push, parse_move, perft
from castling_lattice import LINES, analyze_line, histogram, zeta, rights
from product.c3x_rights_factorial import effects, mobius, summarize, collect


class LatticeTests(unittest.TestCase):
    def test_direct_world_perft(self):
        for name,ply in (('italian',6),('double_long',8),('qgd_black_short',9)):
            b=Board.parse(START)
            for u in LINES[name].split()[:ply]:
                m=parse_move(u);self.assertIn(m,legal(b));b=push(b,m)
            counts=zeta(histogram(b,2))
            for mask in range(16):
                self.assertEqual(counts[mask],perft(replace(b,rights=rights(mask)),2),(name,mask))

    def test_prefix_support(self):
        r=analyze_line('italian',LINES['italian'].split(),0)
        self.assertEqual(r['frames'][6]['worlds'],16)
        self.assertEqual(r['frames'][7]['worlds'],8)
        self.assertEqual(r['frames'][10]['worlds'],4)
        self.assertEqual(r['frames'][10]['prefix_required'],5)

    def test_factorial_and_hold(self):
        v=[-10+8*bool(m&1)+3*bool(m&2)+20*(m&5==5) for m in range(16)]
        self.assertEqual(zeta(mobius(v)),v)
        e=effects(v);self.assertEqual(e['anchored_terms']['Kk'],20)
        self.assertEqual(e['marginal_effects']['K'],dict(numerator=144,denominator=8))
        records=[]
        for m in range(16):
            w=rights(m) or '-';f=START.replace('KQkq',w)
            for c,cp in (('e2e4',v[m]),('d2d4',0)):
                records.append(dict(world=w,candidate=c,kind='forced',fen=f,repeat=1,score_pov='root_side_to_move',depth_requested=10,depth_complete=True,depth=10,bound='none',mate=None,cp=cp))
        s=summarize(records,['e2e4','d2d4'],10)
        self.assertTrue(s['strict_full_none_reversal']);self.assertEqual(s['effects'],e)
        self.assertIsNone(summarize(records[:-1],['e2e4','d2d4'],10)['effects'])
        records[0]['bound']='lower';self.assertIsNone(summarize(records,['e2e4','d2d4'],10)['effects'])
        with self.assertRaises(ValueError):summarize(records+[records[0]],['e2e4','d2d4'],10)

    def test_dispatch(self):
        class B:
            def __init__(self,f,w):self.f=f;self.w=w
            def parse_uci(self,c):self.c=c
        calls=[]
        def observe(b,**kw):
            calls.append(kw);c=kw['candidate'];return dict(kw,fen=b.f,score_pov='root_side_to_move',depth_requested=kw['depth'],depth_complete=True,depth=kw['depth'],bound='none',mate=None,cp=1 if c=='e2e4' else 0)
        r=collect(START,['e2e4','d2d4'],10,2,B,observe)
        self.assertEqual(len(calls),96);self.assertEqual(calls[0]['world'],'-');self.assertEqual(calls[48]['world'],'KQkq')
        self.assertEqual(len(r['summaries']),2);self.assertTrue(all(x['status']=='COMPLETE_FINITE_GAPS' for x in r['summaries']))
        self.assertTrue(all(x['effects']['full_minus_none']==0 for x in r['summaries']))

if __name__=='__main__':unittest.main()
