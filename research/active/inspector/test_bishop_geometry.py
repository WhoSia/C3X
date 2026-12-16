import unittest
from dataclasses import asdict
from collections import Counter
from itertools import combinations
from bishop_geometry import bishop_profile, profiles, square_color


def board(*pieces):
    b = ['.'] * 64
    for square, piece in pieces:
        b[square] = piece
    return ''.join(b)


class BishopGeometryTests(unittest.TestCase):
    def test_same_color_count_is_not_obstruction(self):
        a = bishop_profile(board((2, 'B'), (11, 'P')), 2)
        b = bishop_profile(board((2, 'B'), (13, 'P')), 2)
        self.assertEqual(a.own_same_color_pawns, b.own_same_color_pawns)
        self.assertGreater(a.pawn_removal_gain, b.pawn_removal_gain)
        self.assertEqual(b.pawn_removal_gain, 0)

    def test_enemy_target_and_own_blocker(self):
        a = bishop_profile(board((27, 'B'), (36, 'p'), (18, 'N')), 27)
        self.assertEqual(a.enemy_targets, 1)
        self.assertEqual(a.own_other_blocked_rays, 1)
        self.assertEqual(a.pawn_removal_gain, 0)

    def test_exhaustive_single_pawn_geometry(self):
        counts = Counter()
        for s in range(64):
            empty = bishop_profile(board((s, 'B')), s)
            for p in range(8, 56):
                if s == p or square_color(s) != square_color(p):
                    continue
                b = board((s, 'B'), (p, 'P'))
                a = bishop_profile(b, s)
                self.assertEqual(a.own_same_color_pawns, 1)
                self.assertEqual(a.pawn_removal_gain, empty.empty_targets-a.empty_targets)
                x, y = abs(s % 8-p % 8), abs(s // 8-p // 8)
                expected = 0
                if x == y:
                    dx = 1 if p % 8 > s % 8 else -1
                    dy = 1 if p // 8 > s // 8 else -1
                    expected = 1 + min(7-p % 8 if dx > 0 else p % 8,
                                       7-p // 8 if dy > 0 else p // 8)
                self.assertEqual(a.pawn_removal_gain, expected)
                reflected = ''.join(b[r*8:r*8+8] for r in reversed(range(8))).swapcase()
                c = asdict(bishop_profile(reflected, s ^ 56)); c.pop('square')
                d = asdict(a); d.pop('square')
                self.assertEqual(c, d)
                counts[a.pawn_removal_gain] += 1
        self.assertEqual(sum(counts.values()), 1488)
        print('GEOMETRY_COUNTS', dict(sorted(counts.items())))

    def test_two_pawn_occlusion_interaction(self):
        counts = Counter()
        for s in range(64):
            empty = bishop_profile(board((s, 'B')), s).empty_targets
            squares = [p for p in range(8, 56) if p != s and square_color(p) == square_color(s)]
            gains = {p: empty-bishop_profile(board((s, 'B'), (p, 'P')), s).empty_targets
                     for p in squares}
            for p, q in combinations(squares, 2):
                loss = empty-bishop_profile(board((s, 'B'), (p, 'P'), (q, 'P')), s).empty_targets
                interaction = loss-gains[p]-gains[q]
                self.assertLessEqual(interaction, 0)
                counts[interaction] += 1
        self.assertEqual(sum(counts.values()), 16560)
        self.assertEqual(counts[0], 16000)
        self.assertEqual(min(counts), -6)
        print('OCCLUSION_COUNTS', dict(sorted(counts.items())))

    def test_invalid_and_no_bishops(self):
        self.assertEqual(profiles('.'*64), [])
        for b, s in [('.'*64, 0), ('B', 0), (board((0, 'B')), True), (board((0, 'B')), -1)]:
            with self.assertRaises(ValueError):
                bishop_profile(b, s)


if __name__ == '__main__':
    unittest.main()
