"""Independent C++17 arithmetic cross-check, not a Stockfish binary test."""
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from nnue_outer_eval import evaluate

REFERENCE = r'''
#include <algorithm>
#include <cstdlib>
#include <iostream>
int main() {
    int enable, psq, material, optimism, half, p, q, classical;
    while (std::cin >> enable >> psq >> material >> optimism >> half >> p >> q >> classical) {
        int raw = classical;
        if (enable && std::abs(psq) <= 2048) {
            int n = (1000*p + 1048*q)/(1024*16);
            int c = std::abs(p-q)/16;
            int o = optimism + optimism*(c+std::abs(psq-n))/512;
            int m = material/64;
            raw = (n*(945+m)+o*(150+m))/1024;
        }
        int damped = raw*(200-half)/214;
        std::cout << raw << ' ' << damped << ' ' << std::clamp(damped,-31507,31507) << '\n';
    }
}
'''


class CppOuterParity(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'g++ unavailable; C++ parity not run')
    def test_seeded_cross_language_parity(self):
        rng=random.Random(621)
        rows=[(rng.randrange(2),rng.randint(-3000,3000),rng.randint(0,22000),
               rng.randint(-300,300),rng.randint(0,200),rng.randint(-20000,20000),
               rng.randint(-20000,20000),rng.randint(-50000,50000)) for _ in range(2000)]
        rows.extend((1,psq,12000,o,h,640,1600,50000)
                    for psq in (-2049,-2048,2048,2049) for o in (-100,0,100) for h in (0,99,100,150,200))
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'outer.cpp'; exe=Path(tmp)/'outer'
            src.write_text(REFERENCE,encoding='utf-8')
            subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                            '-fno-sanitize-recover=all',str(src),'-o',str(exe)],check=True,timeout=30)
            data=''.join(' '.join(map(str,row))+'\n' for row in rows)
            result=subprocess.run([str(exe)],input=data,text=True,capture_output=True,check=True,timeout=10)
        observed=[tuple(map(int,line.split())) for line in result.stdout.splitlines()]
        self.assertEqual(len(observed),len(rows))
        for row,actual in zip(rows,observed):
            enable,psq,m,o,h,p,q,classical=row
            r=evaluate(use_nnue=bool(enable),psq=psq,non_pawn_material=m,optimism=o,
                       rule50=h,psqt=p,positional=q,classical=classical)
            self.assertEqual(actual,tuple(r[k] for k in ('before_rule50','after_rule50','final_internal_value')),row)
        print('CPP_REFERENCE_CASES',len(rows))


if __name__=='__main__': unittest.main()
