import unittest
from c3x_state_contrast import START, analyze, world_fens
from harness.c3x_rule_oracle import Board,legal,push,uci,parse_move

# Independent existing move oracle, not an emulation of the engine.
def oracle(fen,line):
    b=Board.parse(fen);frames=[]
    for i in range(len(line)+1):
        moves=legal(b);legal_uci=sorted(map(uci,moves))
        frames.append(dict(fen=b.fen(),legal=legal_uci,castles=sorted(uci(m) for m in moves if b.b[m[0]].lower()=='k' and abs(m[0]-m[1])==2)))
        if i==len(line) or line[i] not in legal_uci:break
        b=push(b,parse_move(line[i]))
    return frames

LINES=[['e2e4','e7e5','g1f3','b8c6','f1c4','g8f6','e1g1'],['d2d4','d7d5','c2c4','e7e6','b1c3','g8f6','b2b4']]
PAIR=['e2e4','d2d4']

class StateTests(unittest.TestCase):
    def test_rights_divergence(self):
        r=analyze(START,'KQkq','-',LINES,PAIR,replay=oracle)
        self.assertEqual(r['root']['counts'],[20,20]);self.assertEqual(r['root']['common'],20)
        p=r['paths'][0];self.assertEqual(p['first_legal_set_divergence_ply'],6);self.assertEqual(p['frames'][6]['a_only'],['e1g1']);self.assertEqual(p['legal_prefix_plies'],[7,6])
        self.assertEqual(r['paths'][1]['legal_prefix_plies'],[7,7]);self.assertEqual(r['search']['status'],'NO_SEARCH_OBSERVATIONS')
    def test_import_and_reversal(self):
        fens=world_fens(START,'KQkq','-');scores=[[20,10],[5,15]]
        obs=dict(engine='SYNTHETIC TEST ONLY',worlds=[dict(fen=f,forced=[dict(move=c,cp=v,depth=75,nodes=100,bound='none',pv=[c]) for c,v in zip(PAIR,s)]) for f,s in zip(fens,scores)])
        obs['worlds'][0]['forced'][0]['pv']=LINES[0]
        report=analyze(START,'KQkq','-',[],PAIR,obs,replay=oracle);r=report['search'];self.assertTrue(r['strict_preference_reversal']);self.assertEqual(r['difference_of_differences_cp'],20)
        self.assertEqual(len(report['paths']),4);self.assertEqual(report['paths'][0]['first_blocked_move'],[None,'e1g1'])
        self.assertEqual(report['paths'][0]['source'],dict(kind='imported_pv',source_world=0,candidate_index=0))
        obs['worlds'][1]['forced'][0]['depth']=74;self.assertEqual(analyze(START,'KQkq','-',[],PAIR,obs,replay=oracle)['search']['status'],'HOLD_INCOMPARABLE')
        obs['worlds'][0]['forced'][0]['pv']=['e2e4','e7e4']
        with self.assertRaisesRegex(ValueError,'ILLEGAL_PV'):analyze(START,'KQkq','-',[],PAIR,obs,replay=oracle)
    def test_bad_input(self):
        with self.assertRaises(ValueError):analyze(START,'KQkq','KQkq',[],PAIR,replay=oracle)
        with self.assertRaises(ValueError):analyze(START,'KQkq','-',[],['e1g1','e2e4'],replay=oracle)
        with self.assertRaises(ValueError):world_fens(START,'KK','-')

if __name__=='__main__':unittest.main()
