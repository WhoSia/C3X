import os
import unittest
from pathlib import Path
import capture_outer_native as C
from nnue_eval_explainer import explain
from nnue_outer_eval import evaluate


def row(move, used=None, tag=0, depth=1, pv_idx=0, now=None, psqt=300):
    op = [psqt, 200, 50, 6000, 108, 0, 0]
    v = evaluate(use_nnue=True, psqt=op[0], positional=op[1], psq=op[2], non_pawn_material=op[3], optimism=op[4], rule50=op[5])['final_internal_value']
    used = v if used is None else used
    return {'fen': '4k3/8/8/8/8/8/8/4K3 b - - 0 1', 'move': move, 'depth': depth, 'pv_idx': pv_idx, 'tag': tag,
            'used': used, 'now': used if now is None else now, 'op': op, 'src': [0, 108, 0, 1, 1]}


class CaptureTests(unittest.TestCase):
    def receipt(self, a, b):
        return {'schema': 'c3x-sf16-outer-pair-v2', 'source_commit': C.SOURCE, 'network_sha256': C.NETWORK, 'engine_sha256': 'a'*64,
                'side_to_move': 'black', 'candidates': [C.candidate(a), C.candidate(b)]}

    def test_receipt_contract(self):
        self.assertEqual(explain(self.receipt(row('e2e4'), row('d2d4', psqt=900)))['status'], 'SUPPLIED_RECEIPT_ARITHMETIC_MATCH')
        self.assertEqual(explain(self.receipt(row('e2e4'), row('d2d4', tag=1)))['reason'], 'EVAL_SOURCE_NOT_FRESH')
        self.assertEqual(explain(self.receipt(row('e2e4'), row('d2d4', used=9999)))['reason'], 'OUTER_RECEIPT_VALUE_MISMATCH')

    def test_verdict_boundaries(self):
        v = lambda x: C.verdict(x, .8, .5, 'HIGH', 'LOW')['status']
        self.assertEqual([v([.8]), v([.5]), v([.6]), v([])], ['HIGH', 'LOW', 'INCONCLUSIVE', 'HOLD'])

    def test_width_needs_a_varying_recomputation(self):
        def runs(nows):
            return [('p', 'e2e4', [row('e2e4', used=5, tag=1, depth=C.DEPTH, pv_idx=i, now=n) for i, n in enumerate(nows)], None)]
        self.assertEqual(C.width(runs([1, 2]))['status'], 'SUPPORTED')
        self.assertEqual(C.width(runs([5, 5]))['status'], 'HOLD')

    @unittest.skipUnless(os.environ.get('C3X_SF16_SRC'), 'C3X_SF16_SRC unset: HOLD')
    def test_edit_anchors_are_unique_in_pinned_source(self):
        for name, edits in C.EDITS.items():
            text = (Path(os.environ['C3X_SF16_SRC'])/name).read_text()
            for old, new in edits:
                self.assertEqual(text.count(old), 1, (name, old))
                text = text.replace(old, new)


if __name__ == '__main__':
    unittest.main()
