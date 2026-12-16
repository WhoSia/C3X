import random
import unittest
from concept_history import replay
from harness.c3x_rule_oracle import Board, START, legal, push, uci


class HistoryTests(unittest.TestCase):
    def test_exchange_and_bishop_actor(self):
        r = replay(START,['e2e4','d7d5','e4d5','d8d5'])
        self.assertEqual(r['captures'], {'p':1,'P':1})
        self.assertEqual(r['events'][2]['actor'],'e2')
        self.assertEqual(r['events'][3]['capture']['actor'],'e2')
        self.assertEqual(r['events'][3]['actor'],'d8')

    def test_en_passant(self):
        r = replay(START,['e2e4','a7a6','e4e5','d7d5','e5d6'])
        self.assertEqual(r['events'][-1]['capture'], {'actor':'d7','piece':'p','square':'d5'})

    def test_promotion_capture_and_castle(self):
        r = replay('1r5k/P7/8/8/8/8/8/7K w - - 0 1',['a7b8b'])
        self.assertEqual(r['captures'],{'r':1})
        self.assertEqual(r['promotion_delta'],{'P':-1,'B':1})
        self.assertEqual(r['events'][0]['bishops'][0]['actor'],'a7')
        r = replay('4k3/8/8/8/8/8/8/4K2R w K - 0 1',['e1g1','e8d7','f1f7'])
        self.assertEqual(r['events'][0]['castle_rook_actor'],'h1')
        self.assertEqual(r['events'][2]['actor'],'h1')

    def test_invalid_and_empty(self):
        self.assertEqual(replay(START,[])['events'],[])
        for moves in (['e2e5'],['e2e4junk'],['e2e4','e4e5']):
            with self.assertRaises(ValueError): replay(START,moves)
        with self.assertRaises(ValueError): replay(START,['e2e4'],max_plies=0)

    def test_seeded_legal_histories(self):
        rng=random.Random(621)
        count=0
        for _ in range(24):
            state=Board.parse(START); moves=[]
            for _ in range(48):
                options=legal(state)
                if not options: break
                m=rng.choice(options); moves.append(uci(m));state=push(state,m)
            r=replay(START,moves)
            self.assertEqual(r['final_fen'],state.fen())
            count+=len(moves)
        print('REPLAYED_PLIES',count)


if __name__=='__main__': unittest.main()
