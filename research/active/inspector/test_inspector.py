import copy
import json
import random
import tempfile
import unittest
from pathlib import Path
from inspector import audit, clip, contrast, inspect_activation, load, square, trunc


def fixture():
    fc0 = [-12345, -64, 0, 63, 64, 8128, 32767, -32768] + [0]*7 + [-8193]
    fc1 = [-1, 63, 64, 8192] * 8
    a = dict(fc0=fc0, fc1=fc1, ac1=[clip(x) for x in fc1],
             mixed0=[square(x) for x in fc0[:15]]+[clip(x) for x in fc0[:15]],
             transform=[0]*1536, meta=[0, -31, 1])
    w = list(range(-16, 16)); bias = -37
    v = bias + sum(x*y for x,y in zip(w, a['ac1']))
    skip = trunc(fc0[15]*9600, 8128)
    a['scalar'] = [v, skip, v+skip]
    return a, {str(i):dict(weights=w.copy(), bias=bias) for i in range(8)}


class InspectorTests(unittest.TestCase):
    def test_activation_and_negative_truncation(self):
        a, g = fixture()
        self.assertEqual(trunc(-5, 2), -2)
        self.assertEqual(square(-8192), 127)
        self.assertEqual(clip(-64), 0)
        self.assertEqual(inspect_activation(a,g)['positional'], a['scalar'][2])

    def test_corrupted_trace_rejected(self):
        a, g = fixture()
        for key in ('ac1','mixed0','scalar','fc0','meta','transform'):
            b = copy.deepcopy(a)
            if key == 'fc0': b[key][-1] += 100
            elif key == 'meta': b[key][0] = 8
            elif key == 'transform': b[key][0] = True
            else: b[key][0] += 1 if b[key][0] < 127 else -1
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect_activation(b,g)

    def test_symmetric_decomposition_against_two_paths(self):
        rng = random.Random(42)
        def sample():
            x = [rng.randrange(128) for _ in range(32)]
            w = [rng.randrange(-128,128) for _ in x]
            bias, skip = rng.randrange(-500,500), rng.randrange(-500,500)
            return dict(ac1=x,w=w,bias=bias,skip=skip,turn=0,bucket=rng.randrange(8),psqt=0,positional=sum(i*j for i,j in zip(x,w))+bias+skip)
        for _ in range(4096):
            a,b = sample(),sample(); d = contrast(a,b)
            def f(head,state):
                return head['bias']+sum(w*x for w,x in zip(head['w'],state['ac1']))
            self.assertEqual(sum(d['activation2']),f(a,a)-f(a,b)+f(b,a)-f(b,b))
            self.assertEqual(sum(d['head2'])+d['bias2'],f(a,a)-f(b,a)+f(a,b)-f(b,b))
            rev = contrast(b,a)
            for k in ('activation2','head2'):
                self.assertEqual(d[k],[-v for v in rev[k]])
            for k in ('bias2','skip2','positional_delta2','psqt_delta'):
                self.assertEqual(d[k],-rev[k])

    def test_missing_and_duplicate_contract(self):
        a,g = fixture()
        r = dict(case='id',family='g',split='test',pair=['a1a2','b1b2'],mover_white=True,children=[dict(uci='a1a2',activation=a,trace=dict(status='DIRECT_STATIC_TRACE_OK')),dict(uci='b1b2',activation=None,trace=dict(status='IN_CHECK_EVAL_NOT_AVAILABLE'))])
        d = dict(records=[r],missing_children=1)
        self.assertEqual(audit(d,g)['counts']['missing_pairs'],1)
        d['records'].append(r)
        with self.assertRaisesRegex(ValueError,'ROOT_IDENTITY'): audit(d,g)

    def test_wrong_archive_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'wrong.zip'; p.write_bytes(b'invalid')
            with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA_b'): load(p,'b')

if __name__ == '__main__':
    unittest.main()
