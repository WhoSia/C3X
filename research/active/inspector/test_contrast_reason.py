import copy
import unittest
from contrast_reason import candidate_facts, grouped_paths, search_evidence, PATHS
from recover_fc1 import infer_tail
from harness.c3x_rule_oracle import Board, parse_move


class ReasonTests(unittest.TestCase):
    def test_grouped_paths_and_order_reversal(self):
        coef=[[0]*32 for _ in range(31)]
        coef[1][0]=64; coef[2][0]=-64; coef[16][0]=2
        head={'bias':-3,'weights':[2]+[0]*31}
        a=infer_tail([128,64]+[0]*14,coef,head)
        b=infer_tail([64,128]+[0]*14,coef,head)
        x=grouped_paths(a,b,coef,head,'fixture')
        y=grouped_paths(b,a,coef,head,'fixture')
        self.assertEqual(sum(g['sum_raw'] for g in x['groups']),PATHS*x['fc2_delta'])
        self.assertEqual([g['sum_raw'] for g in x['groups']],[-g['sum_raw'] for g in y['groups']])
        self.assertEqual(x['fc2_delta'],-y['fc2_delta'])
        broken=copy.deepcopy(a);broken['fc1'][0]+=1
        with self.assertRaisesRegex(ValueError,'PATH_PARITY'):grouped_paths(broken,b,coef,head,'fixture')

    def test_same_victim_different_actors(self):
        b=Board.parse('2r2rk1/1b1n3p/p5pP/6p1/N2NpP2/1P2K3/2P5/R5R1 w - - 0 31')
        a,d=[candidate_facts(b,parse_move(u)) for u in ('g1g5','f4g5')]
        self.assertEqual((a['victim_square'],d['victim_square']),('g5','g5'))
        self.assertEqual(set(d['replies'])-set(a['replies']),{'f8f1','f8f2','f8f3'})
        self.assertEqual((a['recaptures'],d['recaptures']),([],[]))

    def test_search_scope_and_pv(self):
        b=Board.parse('2r2rk1/1b1n3p/p5pP/6p1/N2NpP2/1P2K3/2P5/R5R1 w - - 0 31')
        moves=list(map(parse_move,('g1g5','f4g5')))
        c=[{'judge':dict(kind='CP',cp=134,depth=11,nodes=20013,pv_uci=['f8f6'])},{'judge':dict(kind='CP',cp=0,depth=11,nodes=20025,pv_uci=['d7e5'])}]
        self.assertEqual(search_evidence(b,moves,c)['delta_mover_cp'],134)
        c[0]['judge']['depth']=12
        self.assertFalse(search_evidence(b,moves,c)['comparable'])
        c[0]['judge']['pv_uci']=['f8f1']
        with self.assertRaisesRegex(ValueError,'PV_REPLAY'):search_evidence(b,moves,c)


if __name__=='__main__':unittest.main()
