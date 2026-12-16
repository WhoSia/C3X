import unittest
from c3x_dynamics_report import analyze, markdown, summarize, from_board


def board(**pieces):
    b=['.']*64
    for s,p in pieces.items(): b[ord(s[0])-97+8*(int(s[1])-1)]=p
    return ''.join(b)


def fixture():
    root=board(c1='B',d2='P',e5='p')
    moved=board(c1='B',d4='P',e5='p')
    paths={'d2d4':[root,moved,moved], 'd2d3':[root,root]}
    report={'forced_root_depths':[4,8],'root_candidates':[]}
    for u,pv in [('d2d4',['d2d4','h8h7']),('d2d3',['d2d3'])]:
        report['root_candidates'].append({'move_uci':u,'forced_root_evaluations':{
            '4':{'depth':4,'pv_uci':pv,'bound':'none'},
            '8':{'depth':8,'pv_uci':pv,'bound':'none'}}})
    return report,lambda pv: paths[pv[0]]


class DynamicsTests(unittest.TestCase):
    def test_matched_depth_and_censoring(self):
        r,replay=fixture(); d=analyze(r,replay)
        self.assertEqual(d['reported_depth'],8)
        self.assertEqual(d['common_plies'],1)
        self.assertEqual(d['paths'][0]['bishop']['B']['trajectory'],[0,5])
        self.assertEqual(d['paths'][1]['bishop']['B']['trajectory'],[0,0])
        self.assertEqual(d['paths'][0]['pawn_contact']['net'],1)
        self.assertIn('백 비숍 대상 칸',markdown(d))
        self.assertIn('인과 설명은 아직 확인하지 못했다',markdown(d))

    def test_fallback_and_hold(self):
        r,replay=fixture(); r['root_candidates'][1]['forced_root_evaluations']['8']['depth']=9
        self.assertEqual(analyze(r,replay)['reported_depth'],4)
        r['root_candidates'][1]['forced_root_evaluations']['4']['pv_uci']=['a1a2']
        d=analyze(r,replay);self.assertEqual(d['status'],'HOLD')
        self.assertIn('보류',markdown(d))

    def test_replay_contract(self):
        r,_=fixture()
        with self.assertRaises(ValueError): analyze(r,lambda pv: [])
        self.assertEqual(summarize([2,5,1,2],3),{'trajectory':[0,3,-1,0],'net':0,'peak':3,'trough':-1,'exposure':2,'first_gain_ply':1})

    def test_adapter_rejects_illegal_pv_and_preserves_root(self):
        r,_=fixture(); r['input_fen']='root'
        class Piece:
            def __init__(self, symbol): self._symbol=symbol
            def symbol(self): return self._symbol
        class Board:
            def __init__(self): self.legal_moves=['d2d4','d2d3']; self.pushed=[]
            def fen(self, **kwargs): return 'root'
            def copy(self, **kwargs): return Board()
            def piece_at(self,i): return Piece('B') if i==2 else None
            def parse_uci(self,u): return u
            def push(self,m): self.pushed.append(m); self.legal_moves=[]
        b=Board()
        self.assertEqual(from_board(b,r)['reason'],'PV_REPLAY_OR_MEASUREMENT_FAILED')
        self.assertEqual(b.pushed,[])
        r['input_fen']='wrong'
        with self.assertRaises(ValueError): from_board(b,r)

    def test_inventory_change_is_displayed(self):
        r,_=fixture(); root=board(a1='R',a8='r'); after=board(a8='R')
        d=analyze(r,lambda pv: [root,after,after] if pv[0]=='d2d4' else [root,root])
        self.assertIn('r: A -1, B +0',markdown(d))

    def test_same_endpoint_different_path(self):
        r,replay=fixture(); r['root_candidates'][1]['forced_root_evaluations']['8']['pv_uci'].append('h8h7')
        a=replay(['d2d4']); b=[a[0],a[0],a[-1]]
        d=analyze(r,lambda pv:a if pv[0]=='d2d4' else b)
        x,y=[p['bishop']['B'] for p in d['paths']]
        self.assertEqual(x['net'],y['net']);self.assertEqual((x['exposure'],y['exposure']),(10,5))


if __name__=='__main__': unittest.main()
