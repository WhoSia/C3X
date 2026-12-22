"""Native parity: full NNUE reconstruction vs 1061 archived SF16 traces.

Preregistered 2026-12-23 (Claude) before first execution.

Hypothesis H: with the pinned network bytes (SHA-256 inspector.NETWORK),
board -> indices() -> feature transform/PSQT -> FC0 -> FC1 -> FC2 + skip
reproduces every field of every archived native R82B/R82C trace. This is the
first test whose reference is a native engine run and whose parameters are the
original network rather than values recovered from the same traces.

Decision rule (frozen): PASS iff
  * 706 B + 355 C traces are all exact on psqt, transform[1536], fc0, mixed0,
    fc1, ac1 and scalar; no trace may be skipped;
  * each index mutant M1..M4 (test_nnue_index_cpp) breaks >=1 trace, else the
    comparison is non-discriminating -> FAIL. Counts are printed;
  * FC1 weights/biases recovered on 2026-12-09 from B-train traces only equal
    the network's own bytes in all 7 identified buckets (skipped without the
    archived recovery JSON).
HOLD (skip, never PASS): C3X_SF16_NET or C3X_R82_DIR unset, or SHA mismatch.

Exposed cohort: arithmetic parity only, no concept, search or value claim.
"""
import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import nnue_transformer as T
from inspector import CATALOG, NETWORK
from nnue_stacks import forward
from test_nnue_index_cpp import mutant

FC1_SHA = '8a1c36b6b71b85dde4e86a564ff4e0188e2bf40145a75ea656824db75786edd5'


def pinned(env, name, digest):
    base = os.environ.get(env)
    if not base:
        return None
    p = Path(base) / name if name else Path(base)
    return p if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == digest else None


class ArchiveNativeParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        net = pinned('C3X_SF16_NET', '', NETWORK)
        zips = [pinned('C3X_R82_DIR', f'c3x-r82{k}-native.zip', CATALOG[k][0]) for k in 'bc']
        if net is None or None in zips:
            raise unittest.SkipTest('pinned network or R82B/C archives missing: HOLD')
        cls.params = T.parameters(net.read_bytes())
        cls.rows = {k: [(b, c['activation']) for r, _, kids in T.cohort(z, k)
                        for b, c in zip(kids, r['children']) if c['activation'] is not None]
                    for k, z in zip('bc', zips)}

    def failures(self, rows):
        _, bias, w, p, stacks = self.params
        bad = 0
        for b, a in rows:
            t = T.transform(b, bias, w, p)
            out = forward(stacks[t['bucket']], t['transform'])
            bad += not (t['bucket'] == a['meta'][0] and t['psqt'] == a['meta'][1]
                        and t['transform'] == a['transform'] and all(a[k] == v for k, v in out.items()))
        return bad

    def test_all_traces_exact(self):
        self.assertEqual({k: len(v) for k, v in self.rows.items()}, {'b': 706, 'c': 355})
        self.assertEqual({k: self.failures(v) for k, v in self.rows.items()}, {'b': 0, 'c': 0})

    def test_index_mutants_break_parity(self):
        rows = self.rows['b'] + self.rows['c']
        for kind in ('M1', 'M2', 'M3', 'M4'):
            with self.subTest(kind=kind), mock.patch.object(T, 'indices', mutant(kind)):
                n = self.failures(rows)
                print(f'{kind}: {n}/{len(rows)} traces broken')
                self.assertGreater(n, 0)

    def test_recovered_fc1_equals_network(self):
        f = pinned('C3X_R82_DIR', '../results/fc1_verified.json', FC1_SHA)
        if f is None:
            self.skipTest('archived FC1 recovery JSON missing: HOLD')
        seen = 0
        for k, r in json.loads(f.read_text())['buckets'].items():
            if 'coefficients' not in r:
                continue
            bias, w = self.params[4][int(k)][1]
            got = np.array(r['coefficients'], dtype=np.int64)
            np.testing.assert_array_equal(got[0], bias)
            np.testing.assert_array_equal(got[1:].T, w)
            seen += 1
        self.assertEqual(seen, 7)


if __name__ == '__main__':
    unittest.main()
