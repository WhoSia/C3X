"""Differential test: C3X `indices()` vs pinned SF16 `HalfKAv2_hm::make_index`.

Preregistered 2026-12-22 (Claude, equal co-developer) before first execution.

Hypothesis H: for every perspective, own-king square, piece and occupied
square, `nnue_transformer.indices()` emits exactly the feature index that the
pinned Stockfish 16 source (68e1e9b3) computes with
`OrientTBL`/`PieceSquareIndex`/`KingBuckets` in half_ka_v2_hm.{h,cpp}.

Data: exhaustive synthetic boards, one per (perspective, own king square,
piece type/colour, square), with the enemy king on a fixed non-colliding
square. Legality is irrelevant: make_index is a pure table function.

Metric / decision rule (frozen):
  * PASS iff 0 mismatches over all enumerated features.
  * Discrimination control: each mutant M1..M4 (no mirror, absolute colour,
    no black rank flip, bucket 0) must mismatch the C++ reference on >=1
    feature; otherwise the test itself is non-discriminating -> FAIL.
Stop/HOLD: source directory absent (env C3X_SF16_SRC), file SHA-256 not the
pinned bytes, or no C++17 compiler -> unittest skip (HOLD, never PASS).

Scope: index arithmetic only. Not accumulator scheduling, network bytes,
native search or learned semantics.
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from nnue_transformer import indices

PINNED = {
    'half_ka_v2_hm.h': '145ce4b4136ad866569626ba60c7b3459f9dc3827988de0cd697e32a74088b6d',
    'half_ka_v2_hm.cpp': 'db19e6835e017e58a16f31fe12c32895ebd5622ef477030b2b6b21c4ed60f154',
}
# SF16 Piece codes: W_PAWN..W_KING = 1..6, B_PAWN..B_KING = 9..14.
SF_PIECE = {p: i + 1 for i, p in enumerate('PNBRQK')} | {p: i + 9 for i, p in enumerate('pnbrqk')}

DRIVER = r'''
#include <iostream>
#include "exposed_half_ka_v2_hm.h"
using namespace Stockfish;
using namespace Stockfish::Eval::NNUE::Features;
namespace Stockfish::Eval::NNUE::Features {
MAKE_INDEX_SOURCE
}
int main() {
    int c, s, pc, k;
    while (std::cin >> c >> s >> pc >> k)
        std::cout << (c == 0 ? HalfKAv2_hm::make_index<WHITE>(Square(s), Piece(pc), Square(k))
                             : HalfKAv2_hm::make_index<BLACK>(Square(s), Piece(pc), Square(k))) << '\n';
}
'''


def source_dir():
    raw = os.environ.get('C3X_SF16_SRC')
    if not raw:
        return None
    src = Path(raw).expanduser().resolve()
    feat = src / 'nnue' / 'features'
    for name, digest in PINNED.items():
        f = feat / name
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
            return None
    return src


def cases():
    """Yield (perspective, own_king, other_king, piece, square)."""
    for persp in (1, -1):
        own, other = ('K', 'k') if persp == 1 else ('k', 'K')
        for ksq in range(64):
            okq = 63 - ksq if 63 - ksq != ksq else 0
            for piece in 'PNBRQpnbrq' + other:
                for s in range(64):
                    if s in (ksq, okq) and piece != other:
                        continue
                    if piece == other and s == ksq:
                        continue
                    yield persp, ksq, (s if piece == other else okq), piece, s


def board(ksq, own, okq, other, piece=None, s=None):
    b = ['.'] * 64
    b[ksq] = own
    b[okq] = other
    if piece is not None:
        b[s] = piece
    return SimpleNamespace(b=''.join(b))


def mutant(kind):
    def f(bd, persp):
        k = bd.b.index('K' if persp == 1 else 'k'); fl = k % 8; r = k // 8
        bucket = 0 if kind == 'M4' else ((7 - r if persp == 1 else r) * 4 + min(fl, 7 - fl))
        flip = 56 if (persp == -1 and kind != 'M3') else 0
        orient = flip ^ (7 if (fl < 4 and kind != 'M1') else 0)
        out = []
        for s, p in enumerate(bd.b):
            if p == '.':
                continue
            colour = int(p.islower()) if kind == 'M2' else int(p.isupper() != (persp == 1))
            t = 10 if p.lower() == 'k' else 2 * 'pnbrq'.index(p.lower()) + colour
            out.append(bucket * 704 + t * 64 + (s ^ orient))
        return sorted(out)
    return f


@unittest.skipUnless(shutil.which('g++') or shutil.which('clang++'), 'C++ compiler missing: HOLD')
class MakeIndexDifferential(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = source_dir()
        if src is None:
            raise unittest.SkipTest('pinned SF16 source missing or hash mismatch (C3X_SF16_SRC): HOLD')
        cpp = (src / 'nnue/features/half_ka_v2_hm.cpp').read_text()
        m = re.search(r'template<Color Perspective>\s*inline IndexType HalfKAv2_hm::make_index\(.*?\n  \}', cpp, re.S)
        if not m:
            raise AssertionError('make_index definition not found verbatim')
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        # make_index is a private static member. Copy the pinned header with
        # exactly two edits: absolute includes and a leading `public:`.
        feat = src / 'nnue' / 'features'
        header = (feat / 'half_ka_v2_hm.h').read_text()
        for rel in ('../nnue_common.h', '../../evaluate.h', '../../misc.h'):
            header = header.replace(f'#include "{rel}"', f'#include "{(feat / rel).resolve()}"', 1)
        if header.count('class HalfKAv2_hm {') != 1:
            raise AssertionError('class declaration not found verbatim')
        header = header.replace('class HalfKAv2_hm {', 'class HalfKAv2_hm { public:', 1)
        (d / 'exposed_half_ka_v2_hm.h').write_text(header)
        (d / 'driver.cpp').write_text(DRIVER.replace('MAKE_INDEX_SOURCE', m.group(0)))
        cxx = shutil.which('g++') or shutil.which('clang++')
        built = subprocess.run([cxx, '-std=c++17', '-O1', '-I', str(d), '-I', str(src), str(d / 'driver.cpp'), '-o', str(d / 'drv')],
                               capture_output=True, text=True)
        if built.returncode:
            raise AssertionError('driver build failed:\n' + built.stderr[-4000:])
        cls.rows = list(cases())
        feed = '\n'.join(f'{0 if p == 1 else 1} {s} {SF_PIECE[pc]} {k}' for p, k, _, pc, s in cls.rows)
        out = subprocess.run([str(d / 'drv')], input=feed, capture_output=True, text=True, check=True).stdout.split()
        cls.ref = list(map(int, out))
        assert len(cls.ref) == len(cls.rows)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _mismatches(self, fn):
        bad = 0
        for (persp, ksq, okq, piece, s), want in zip(self.rows, self.ref):
            own, other = ('K', 'k') if persp == 1 else ('k', 'K')
            if piece == other:
                bd = board(ksq, own, s, other)  # the feature is the enemy king itself
            else:
                bd = board(ksq, own, okq, other, piece, s)
            got = set(fn(bd, persp))
            bad += want not in got
        return bad

    def test_indices_match_pinned_source(self):
        self.assertGreater(len(self.rows), 80000)
        self.assertEqual(self._mismatches(indices), 0)

    def test_mutants_are_rejected(self):
        for kind in ('M1', 'M2', 'M3', 'M4'):
            with self.subTest(kind=kind):
                self.assertGreater(self._mismatches(mutant(kind)), 0)


if __name__ == '__main__':
    unittest.main()
