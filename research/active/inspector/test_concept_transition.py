import unittest
from concept_transition import snapshot, transition


def board(**pieces):
    cells = ['.']*64
    for s, p in pieces.items():
        cells[ord(s[0])-97+8*(int(s[1])-1)] = p
    return ''.join(cells)


class ConceptTransitionTests(unittest.TestCase):
    def test_pawn_contact_activates_bishop(self):
        a = board(c1='B', d2='P', e5='p')
        b = board(c1='B', d4='P', e5='p')
        r = transition(a, b)
        self.assertEqual(r['contacts_added'], [(27, 36)])
        self.assertEqual(r['bishop_target_delta']['B'], 5)
        self.assertFalse(any(r['inventory_delta'].values()))
        self.assertEqual(r['opened_files'], [])

    def test_exchange_vector_retains_asymmetry(self):
        a = board(a1='R', a8='r', b8='n', c8='b')
        b = board(a8='r')
        r = transition(a,b)
        self.assertEqual({p:v for p,v in r['inventory_delta'].items() if v},
                         {'R':-1,'n':-1,'b':-1})
        self.assertEqual(transition(b,a)['inventory_delta'], {p:-v for p,v in r['inventory_delta'].items()})

    def test_contact_counted_once_and_file_opening(self):
        a = board(d4='P', e5='p')
        b = board(e5='P')
        self.assertEqual(snapshot(a)['contacts'], [(27,36)])
        r = transition(a,b)
        self.assertEqual(r['contacts_removed'], [(27,36)])
        self.assertEqual(r['opened_files'], [3])
        self.assertEqual(r['inventory_delta']['p'], -1)

    def test_promotion_not_assumed_capture(self):
        r = transition(board(a7='P'), board(a8='Q'))
        self.assertEqual(r['inventory_delta']['P'], -1)
        self.assertEqual(r['inventory_delta']['Q'], 1)
        self.assertEqual(r['opened_files'], [0])

    def test_reflection_and_no_wrap(self):
        a = board(h4='P', a6='p', d4='P', e5='p', c1='B')
        reflect = lambda x: ''.join(x[i:i+8] for i in range(56,-1,-8)).swapcase()
        x, y = snapshot(a), snapshot(reflect(a))
        self.assertEqual(x['contacts'], [(27,36)])
        self.assertEqual(y['contacts'], [(36^56,27^56)])
        self.assertEqual(x['bishop_targets']['B'], y['bishop_targets']['b'])
        self.assertEqual(transition(a,a)['contacts_added'], [])
        with self.assertRaises(ValueError): snapshot('x'*64)


if __name__ == '__main__':
    unittest.main()
