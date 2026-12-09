import random
import unittest
from recover_fc1 import N, OUT, solve, predict, parity


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(31)
        self.coef = [[rng.randrange(-20000,20000) for _ in range(OUT)]] + [[rng.randrange(-128,128) for _ in range(OUT)] for _ in range(N-1)]
        self.x = [[1]+[0]*(N-1)] + [[1]+[int(i==j) for i in range(N-1)] for j in range(N-1)]
        self.y = [predict(x,self.coef) for x in self.x]

    def test_exact_recovery(self):
        result = solve(self.x,self.y)
        self.assertEqual(result['rank_mod_p'], N)
        self.assertEqual(result['coefficients'], self.coef)
        self.assertEqual(parity(self.x,self.y,result['coefficients']),N)

    def test_underdetermined(self):
        result = solve(self.x[:12],self.y[:12])
        self.assertEqual(result['status'],'HOLD_MODULAR_RANK')
        self.assertNotIn('coefficients',result)

    def test_inconsistent(self):
        with self.assertRaisesRegex(ValueError,'INCONSISTENT_TRAIN'):
            solve(self.x+[self.x[0]],self.y+[[self.y[0][0]+1]+self.y[0][1:]])

    def test_illegal_weight(self):
        coef = [r.copy() for r in self.coef]
        coef[1][0] = 128
        with self.assertRaisesRegex(ValueError,'VECTOR_CONTRACT'):
            solve(self.x,[predict(x,coef) for x in self.x])

if __name__ == '__main__':
    unittest.main()
