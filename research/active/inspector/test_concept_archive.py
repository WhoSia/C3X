import unittest
from copy import deepcopy
from concept_archive import join_case, join_all
from harness.c3x_rule_oracle import Board, legal, push, parse_move, uci


def fixture():
    row = {'case':'x','family':'f','split':'test','fen':'7k/8/8/4p3/8/8/3P4/K1B5 w - - 0 1',
           'pair':['d2d4','d2d3']}
    root = Board.parse(row['fen'])
    row['facts'] = []
    for move in row['pair']:
        replies = sorted(map(uci,legal(push(root,parse_move(move)))))
        row['facts'].append({'uci':move,'replies':replies,'reply_count':len(replies)})
    record = {k:row[k] for k in ('case','family','split','pair')}
    record['mover_white'] = True
    record['children'] = [{'uci':u,'activation':{'meta':[2,0,1],'transform':[i]*1536,'ac1':[i]*32}}
                          for i,u in enumerate(row['pair'])]
    return row,record


class ConceptArchiveTests(unittest.TestCase):
    def test_actual_legal_replay_and_delta(self):
        a,b = fixture()
        r = join_case(a,b)
        self.assertEqual(r['transitions'][0]['contacts_added'], [(27,36)])
        self.assertFalse(r['transitions'][1]['contacts_added'])
        self.assertEqual(r['transform_delta'], [-1]*1536)
        self.assertEqual(r['neural_status'], 'SAME_BUCKET')

    def test_missing_and_cross_bucket(self):
        a,b = fixture()
        b['children'][0]['activation']['meta'][0] = 3
        r = join_case(a,b)
        self.assertEqual(r['neural_status'], 'CROSS_BUCKET')
        self.assertNotIn('ac1_delta',r)
        b['children'][0]['activation'] = None
        self.assertEqual(join_case(a,b)['neural_status'], 'MISSING')

    def test_reject_identity_replay_and_coverage(self):
        a,b = fixture()
        for key in ('case','family','split'):
            c=deepcopy(b);c[key]='bad'
            with self.assertRaises(ValueError): join_case(a,c)
        c=deepcopy(a);c['facts'][0]['replies']=[]
        with self.assertRaises(ValueError): join_case(c,b)
        with self.assertRaises(ValueError): join_all({'x':a},[])
        with self.assertRaises(ValueError): join_all({'x':a},[b,b])
        self.assertEqual(join_all({'x':a},[b])['counts'], {'SAME_BUCKET':1})

    def test_reject_bad_vector_or_pov(self):
        a,b=fixture()
        c=deepcopy(b);c['mover_white']=False
        with self.assertRaises(ValueError): join_case(a,c)
        c=deepcopy(b);c['children'][0]['activation']['ac1'][0]=128
        with self.assertRaises(ValueError): join_case(a,c)


if __name__ == '__main__':
    unittest.main()
