"""Deterministic tests for the sixteen-world castling-rights prototype.

python-chess (CI pins chess==1.11.2) independently checks FEN validity, legal
moves and the clearing lines. Static-evaluation numbers are the module's own
hand-set baseline, not Stockfish or an NNUE.
"""
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

import chess

import castling_sixteen as S
from harness.c3x_rule_oracle import START, Board, legal, parse_move, push, uci

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CUBE = {(m | (1 << i), m) for i in range(4) for m in range(16) if not m & (1 << i)}


def mirrored_fen(fen):
    """File mirror a<->h: reverse each rank and swap K<->Q flags."""
    pos, turn, rights, ep, half, full = fen.split()
    rows = []
    for rank in pos.split('/'):
        squares = ''.join('.' * int(c) if c.isdigit() else c for c in rank)[::-1]
        out, empty = '', 0
        for ch in squares:
            if ch == '.':
                empty += 1
                continue
            out += (str(empty) if empty else '') + ch
            empty = 0
        rows.append(out + (str(empty) if empty else ''))
    flipped = ''.join(c for c in 'KQkq' if {'K': 'Q', 'Q': 'K', 'k': 'q', 'q': 'k'}.get(c, c) in rights)
    return ' '.join(('/'.join(rows), turn, flipped or '-', ep, half, full))


class MaskAlgebraTests(unittest.TestCase):
    def test_round_trip_all_16(self):
        self.assertEqual([S.mask(S.world(m)) for m in range(16)], list(range(16)))
        self.assertEqual(S.world(0), '-')
        self.assertEqual(S.world(15), 'KQkq')

    def test_rejects_noncanonical_worlds(self):
        for bad in ('', 'QK', 'KK', 'X', 'KQx', 'KqQ'):
            with self.assertRaises(ValueError):
                S.mask(bad)

    def test_color_swap_mask_swaps_wings_and_is_an_involution(self):
        self.assertEqual([S.color_swap_mask(1 << i) for i in range(4)], [4, 8, 1, 2])
        for m in range(16):
            self.assertEqual(S.color_swap_mask(S.color_swap_mask(m)), m)
            self.assertEqual(S.color_swap_mask(15 ^ m), 15 ^ S.color_swap_mask(m))
        self.assertEqual(S.color_swap(S.color_swap(Board.parse(S.SPARSE))), Board.parse(S.SPARSE))

    def test_all_24_bit_permutations_are_hypercube_automorphisms(self):
        for perm in itertools.permutations(range(4)):
            image = set()
            for hi, lo in CUBE:
                f = lambda m: sum(1 << perm[i] for i in range(4) if m & (1 << i))
                image.add((f(hi), f(lo)))
            self.assertEqual(image, CUBE)

    def test_file_mirror_is_not_a_board_symmetry(self):
        # King moves e1->d1, so no flag stays available although the rights text is legal-looking.
        mirrored = Board.parse(mirrored_fen(S.SPARSE))
        v = S.validity(mirrored)
        self.assertEqual((v['asserted'], v['available'], v['valid']), ('KQkq', '-', False))
        self.assertEqual(v['legal_masks'], [0])


class ValidityAndSuiteTests(unittest.TestCase):
    def test_sixteen_mask_fens_assert_exactly_their_mask(self):
        rows = [r for r in S.fen_suite() if r['id'].startswith('mask-')]
        self.assertEqual(len(rows), 16)
        self.assertEqual({r['mask'] for r in rows}, set(range(16)))
        for r in rows:
            v = S.validity(Board.parse(r['fen']))
            self.assertEqual((v['asserted'], v['available'], v['valid']), (S.world(r['mask']), 'KQkq', True))
            self.assertEqual(len(v['legal_masks']), 16)

    def test_suite_shape_and_invalid_rows(self):
        rows = S.fen_suite()
        self.assertEqual(len(rows), 27)
        invalid = [r for r in rows if r['tag'] == 'INVALID']
        self.assertEqual({r['id'] for r in invalid}, {'invalid-missing-rook', 'invalid-no-rooks'})
        self.assertEqual(S.validity(Board.parse(invalid[0]['fen']))['invalid_flags'], 'K')
        self.assertEqual(S.validity(Board.parse(invalid[1]['fen']))['invalid_flags'], 'KQkq')

    def test_python_chess_agrees_on_validity_and_legal_moves(self):
        for r in S.fen_suite():
            cb, ob = chess.Board(r['fen']), Board.parse(r['fen'])
            if r['tag'] == 'INVALID':
                self.assertFalse(cb.is_valid(), r['id'])
                self.assertTrue(cb.status() & chess.STATUS_BAD_CASTLING_RIGHTS, r['id'])
                continue
            self.assertTrue(cb.is_valid(), r['id'])
            self.assertEqual({m.uci() for m in cb.legal_moves}, {uci(m) for m in legal(ob)}, r['id'])

    def test_clearing_lines_reach_all_16_from_start(self):
        for m in range(16):
            line = S.clearing_line(m)
            self.assertEqual(len(line), 8)
            ob, cb = Board.parse(START), chess.Board()
            for u in line:
                mv = parse_move(u)
                self.assertIn(mv, legal(ob))
                self.assertIn(u, {x.uci() for x in cb.legal_moves})
                ob, _ = push(ob, mv), cb.push_uci(u)
            self.assertEqual(S.mask(ob.rights or '-'), m)
            self.assertEqual(cb.castling_xfen(), S.world(m))
            self.assertEqual(S.reachability(m).fen(), ob.fen())


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.board = Board.parse(S.SPARSE)
        self.events = {e['move']: e for e in S.events(self.board)}

    def test_event_kinds_and_lost_bits(self):
        expect = {'e1g1': ('CASTLING', 'KQ'), 'e1c1': ('CASTLING', 'KQ'),
                  'e1e2': ('KING_MOVE', 'KQ'), 'h1h3': ('ROOK_MOVE', 'K'),
                  'a1a2': ('ROOK_MOVE', 'Q'), 'a1a8': ('ROOK_MOVE+ROOK_CAPTURE', 'Qq'),
                  'h1h8': ('ROOK_MOVE+ROOK_CAPTURE', 'Kk')}
        for u, (kind, lost) in expect.items():
            self.assertEqual((self.events[u]['kind'], self.events[u]['lost']), (kind, lost), u)
        for e in self.events.values():
            self.assertEqual(e['after'], S.world(S.mask(e['before']) & ~S.mask(e['lost'])))

    def test_castling_move_exists_only_in_worlds_with_its_flag(self):
        base = {uci(m) for m in legal(self.board)}
        castles = {'e1g1': 1, 'e1c1': 2}
        for m in range(16):
            got = {uci(x) for x in legal(S.board_world(self.board, m))}
            expected = (base - set(castles)) | {u for u, bit in castles.items() if m & bit}
            self.assertEqual(got, expected, S.world(m))

    def test_sparse_graph_is_monotone_and_counts_events(self):
        g = S.transition_graph(self.board)
        self.assertEqual(g['nodes'], list(range(16)))
        self.assertEqual(len(g['edges']), 400)
        self.assertTrue(all(after & ~before == 0 for before, after, _, _ in g['edges']))
        self.assertEqual(Counter(k for _, _, k, _ in g['edges']),
                         {'ROOK_MOVE': 272, 'KING_MOVE': 80, 'ROOK_MOVE+ROOK_CAPTURE': 32, 'CASTLING': 16})
        for u, bit in (('e1g1', 1), ('e1c1', 2)):
            edges = {(a, b) for a, b, k, m in g['edges'] if k == 'CASTLING' and m == u}
            self.assertEqual(edges, {(m, m & ~3) for m in range(16) if m & bit})

    def test_suite_and_swaps_cover_the_whole_4_cube(self):
        self.assertEqual(S.hypercube_edges(), CUBE)
        adj = {m: {lo for hi, lo in CUBE if hi == m} for m in range(16)}
        seen, stack = {15}, [15]
        while stack:
            for nxt in adj[stack.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        self.assertEqual(seen, set(range(16)))


class SymmetryTests(unittest.TestCase):
    def test_start_is_invariant_under_color_swap_except_turn(self):
        start = Board.parse(START)
        self.assertEqual(S.color_swap(start), replace(start, turn=-1))

    def test_color_swap_equivariance_over_measurement_positions(self):
        rows = S.measurement_positions()
        witnesses = [S.symmetry_witness(r['board']) for r in rows]
        self.assertTrue(all(w['ok'] for w in witnesses))
        self.assertEqual((len(witnesses), sum(w['moves'] for w in witnesses)), (39, 1165))

    def test_factorial_table_and_effects_transform_equivariantly(self):
        b = Board.parse(S.SPARSE)
        t1 = S.factorial(b)['table']
        t2 = S.factorial(S.color_swap(b))['table']
        for m in range(16):
            self.assertEqual(t2[S.color_swap_mask(m)], -t1[m])
        e1, e2 = S.effects(t1)['anchored_terms'], S.effects(t2)['anchored_terms']
        for k in range(1, 16):
            self.assertEqual(e2[S.world(S.color_swap_mask(k))], -e1[S.world(k)])
        m1, m2 = S.effects(t1)['marginal_effects'], S.effects(t2)['marginal_effects']
        for a, c in (('K', 'k'), ('Q', 'q')):
            self.assertEqual(m2[c]['numerator'], -m1[a]['numerator'])


class StaticEvalTests(unittest.TestCase):
    def test_material_and_placement_never_read_rights(self):
        b = Board.parse(S.SPARSE)
        values = {}
        for m in range(16):
            ev = S.static_eval(S.board_world(b, m))
            self.assertEqual((ev['material'], ev['placement']), (0, 0))
            self.assertEqual(ev['white_cp'], ev['rights'])
            values[m] = ev['white_cp']
        self.assertEqual([values[m] for m in (0, 1, 2, 3, 4, 5, 12, 15)],
                         [0, 18, 18, 30, -18, 0, -30, 0])

    def test_sparse_factorial_table_and_mobius_effects(self):
        f = S.factorial(Board.parse(S.SPARSE))
        self.assertEqual(f['table'], [0, 18, 18, 30, -18, 0, 0, 12, -18, 0, 0, 12, -30, -12, -12, 0])
        e = f['effects']
        self.assertEqual((e['baseline'], e['full_minus_none']), (0, 0))
        self.assertEqual({k: v for k, v in e['anchored_terms'].items() if v},
                         {'K': 18, 'Q': 18, 'KQ': -6, 'k': -18, 'q': -18, 'kq': 6})
        self.assertEqual({k: v['numerator'] for k, v in e['marginal_effects'].items()},
                         {'K': 120, 'Q': 120, 'k': -120, 'q': -120})

    def test_unavailable_bits_collapse_in_factorial(self):
        cw = Board.parse('r3k2r/8/8/8/8/8/8/R4RK1 b kq - 0 1')
        f = S.factorial(cw)
        self.assertEqual(f['available'], 'kq')
        self.assertTrue(all(f['table'][m] == f['table'][m | 1] == f['table'][m | 2] for m in range(16)))
        e = f['effects']
        self.assertEqual((e['marginal_effects']['K']['numerator'], e['marginal_effects']['Q']['numerator']), (0, 0))
        self.assertEqual((e['marginal_effects']['k']['numerator'], e['marginal_effects']['q']['numerator']), (-72, -120))

    def test_loss_deltas_partition_and_sparse_values(self):
        b = Board.parse(S.SPARSE)
        rows = {e['move']: e for e in S.loss_deltas(b)}
        self.assertEqual(rows['e1e2'], dict(move='e1e2', kind='KING_MOVE', lost='KQ', delta=-30,
                                            material=0, placement=0, rights_delta=-30, rights_counterfactual=-30))
        self.assertEqual(rows['e1g1'], dict(move='e1g1', kind='CASTLING', lost='KQ', delta=-22, material=0,
                                            placement=2, rights_delta=-24, rights_counterfactual=-30))
        self.assertEqual((rows['a1a8']['delta'], rows['a1a8']['material'], rows['a1a8']['rights_delta'],
                          rows['a1a8']['rights_counterfactual']), (506, 500, 6, 0))
        for row in S.measurement_positions():
            for e in S.loss_deltas(row['board']):
                self.assertEqual(e['delta'], e['material'] + e['placement'] + e['rights_delta'])
                self.assertNotIn(e['kind'], ('OTHER', ''))
                self.assertNotEqual(e['lost'], '-')


class MeasurementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = S.measure()

    def test_coverage_and_counts(self):
        c = self.m['coverage']
        self.assertEqual((c['fen_rows'], c['masks_covered'], c['clearing_lines'], c['hypercube_single_bit_edges']),
                         (27, 16, 16, 32))
        self.assertEqual((c['symmetry_positions'], c['symmetry_moves'], c['symmetry_failures']), (39, 1165, 0))
        self.assertEqual((c['sparse_graph_nodes'], c['sparse_graph_edges']), (16, 400))
        self.assertEqual((self.m['positions_measured'], self.m['positions_skipped_no_rights']), (37, 2))

    def test_aggregate_is_deterministic_and_matches(self):
        again = S.measure()
        self.assertEqual(json.dumps(self.m, sort_keys=True), json.dumps(again, sort_keys=True))
        a = self.m['aggregate']
        self.assertEqual(a['loss_events'], 100)
        self.assertEqual({k: v['n'] for k, v in a['by_kind'].items()},
                         {'ROOK_MOVE': 49, 'KING_MOVE': 42, 'CASTLING': 7, 'ROOK_MOVE+ROOK_CAPTURE': 2})
        self.assertEqual({k: v['n'] for k, v in a['by_lost'].items()},
                         {'KQ': 25, 'kq': 24, 'Q': 20, 'K': 13, 'q': 9, 'k': 7, 'Kk': 1, 'Qq': 1})
        self.assertEqual((a['by_kind']['KING_MOVE']['delta'], a['by_kind']['CASTLING']['rights_delta']), (-864, -168))
        self.assertEqual({k: round(v['mean'], 3) for k, v in a['marginal_effect_mean'].items()},
                         {'K': 9.545, 'Q': 9.545, 'k': -9.857, 'q': -9.514})
        self.assertEqual({k: round(v['mean'], 3) for k, v in a['anchored_term_mean'].items()},
                         {'K': 12.545, 'KQ': -6.0, 'Q': 12.545, 'k': -12.857, 'kq': 6.0, 'q': -12.514})

    def test_cli_writes_output_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'result.json'
            cmd = [sys.executable, str(HERE / 'castling_sixteen.py'), '--output', str(out)]
            first = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(out.read_text(encoding='utf-8'))['schema'], 'c3x-castling-sixteen-v1')
            second = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)


class DocClaimTests(unittest.TestCase):
    """The memo's numbers must agree with measure(): recompute, then compare."""

    @classmethod
    def setUpClass(cls):
        cls.doc = (ROOT / 'docs' / 'research' / 'CASTLING_SIXTEEN_20261231.md').read_text(encoding='utf-8')
        cls.m = S.measure()
        cls.a = cls.m['aggregate']

    def test_coverage_and_baseline_lines_are_the_measured_ones(self):
        e = S.factorial(Board.parse(S.SPARSE))['effects']
        anchored = ', '.join(f'{k} {v}' for k, v in e['anchored_terms'].items() if v)
        self.assertEqual(anchored, 'K 18, Q 18, KQ -6, k -18, q -18, kq 6')
        self.assertIn(anchored, self.doc)
        self.assertIn(f"| Coverage | {self.m['positions_measured']} positions measured", self.doc)
        self.assertIn(f"| {self.m['positions_measured']} positions measured", self.doc)

    def test_aggregate_tables_match(self):
        a, bk = self.a, self.a['by_kind']
        self.assertIn(f"| Loss events | {a['loss_events']}: `ROOK_MOVE` {bk['ROOK_MOVE']['n']}, "
                      f"`KING_MOVE` {bk['KING_MOVE']['n']}, `CASTLING` {bk['CASTLING']['n']}, "
                      f"`ROOK_MOVE+ROOK_CAPTURE` {bk['ROOK_MOVE+ROOK_CAPTURE']['n']} |", self.doc)
        marg = ', '.join(f"`{k}` {v['mean']:+.3f} ({v['n']})" for k, v in a['marginal_effect_mean'].items())
        anch = ', '.join(f"`{k}` {v['mean']:+.3f}" for k, v in a['anchored_term_mean'].items())
        self.assertIn(f'| Mean marginal effect (n) | {marg} |', self.doc)
        self.assertIn(f'| Mean anchored term | {anch} |', self.doc)
        for kind, v in bk.items():
            self.assertIn(f"| `{kind}` | {v['n']} | {v['delta'] / v['n']:+.2f} | "
                          f"{v['rights_delta'] / v['n']:+.2f} | {v['rights_counterfactual'] / v['n']:+.2f} |", self.doc)
        lost = ', '.join(f"`{k}` {v['n']}" for k, v in sorted(a['by_lost'].items(), key=lambda kv: -kv[1]['n']))
        self.assertIn(f'Loss events by lost flag set: {lost}.', self.doc)

    def test_counterfactual_agreement_count(self):
        rows = [e for p in self.m['positions'] for e in p['loss_events']]
        eq = sum(e['rights_delta'] == e['rights_counterfactual'] for e in rows)
        self.assertEqual((eq, len(rows)), (92, 100))
        self.assertIn('| `rights_delta` equals the before-position counterfactual | 92 of 100', self.doc)


if __name__ == '__main__':
    unittest.main()
