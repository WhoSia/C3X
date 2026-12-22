import io
import random
import unittest

try:
    import chess
    import freeze_fresh as N
except ModuleNotFoundError as e:
    if e.name != 'chess':
        raise
    N = None

SCORES = {'a': 0, 'b': -40, 'g': 30, 'z': -300}


def cohort(moves=None, scores=SCORES, **override):
    """60 synthetic roots; moves maps arm -> move on every second root."""
    rows = []
    for i in range(60):
        s = lambda best, nodes=1000, same=100: {'best': best, 'depths': {14: [best, ['cp', '20'], nodes]},
                                                'counts': {'same': same, 'reads': 100, 'applied': 3}}
        r = {'family': i // 2, 'excluded': False, 'clock': i % 3, 'NOHIST': 'a', 'D12': 'b', 'SHAM': 'z',
             'referee': {f'{ref}:{m}': ['cp', str(v)] for ref in 'CAB' for m, v in scores.items()}}
        for a in N.ARMS + ('CLEAN', 'ZERO', 'LEAK'):
            r[a] = s((moves or {}).get(a, 'a') if i % 2 else 'a', 1001 if a in ('PLUS', 'MINUS') else 1000, 50 if a == 'LEAK' else 100)
        for a, f in override.items():
            r[a] = f(i, r[a])
        rows.append(r)
    return rows


def status(rows):
    return {k: v['status'] for k, v in N.decide(rows)['verdicts'].items()}


@unittest.skipIf(N is None, 'python-chess missing: HOLD')
class FreezeFreshTests(unittest.TestCase):
    def test_specific_cost_gain_and_null(self):
        self.assertEqual(status(cohort()), {'P': 'BELOW_2CP', 'R1': 'BELOW_2CP', 'R3': 'BELOW_2CP', 'Q': 'EQUIVALENT'})
        self.assertEqual(status(cohort({'REFRESH': 'b'})), {'P': 'COST', 'R1': 'COST', 'R3': 'COST', 'Q': 'SUPPORTED'})
        self.assertEqual(status(cohort({'REFRESH': 'g'}))['P'], 'GAIN')

    def test_generic_cost_of_any_changed_move_is_not_a_refresh_cost(self):
        s = status(cohort({a: 'b' for a in ('REFRESH', 'PLUS', 'MINUS', 'PERM1')}))
        self.assertEqual((s['P'], s['R1'], s['R3'], s['Q']), ('BELOW_2CP', 'BELOW_2CP', 'COST', 'EQUIVALENT'))

    def test_each_failed_gate_holds_everything(self):
        bad = {'G2': cohort(ZERO=lambda i, x: {**x, 'best': 'b' if i == 7 else x['best']}),
               'G3': cohort(LEAK=lambda i, x: {**x, 'counts': {**x['counts'], 'same': 100}}),
               'G4': cohort(PLUS=lambda i, x: {**x, 'depths': {14: ['a', ['cp', '20'], 1000]}}),
               'G5': cohort(scores={**SCORES, 'z': 0})}
        for name, rows in bad.items():
            d = N.decide(rows)
            self.assertEqual([k for k, g in d['gates'].items() if not g['pass']], [name])
            self.assertEqual({v['status'] for v in d['verdicts'].values()}, {'HOLD'})

    def test_selection_is_order_free_replays_history_and_skips_exposed(self):
        rng, rows = random.Random(1), []
        for g in range(30):
            b = chess.Board()
            for _ in range(40):
                if b.is_game_over():
                    break
                b.push(rng.choice(sorted(b.legal_moves, key=str)))
            rows.append((f'p{g}', [m.uci() for m in b.move_stack]))
        one = N.select(rows, set(), 12)
        self.assertEqual(one, N.select(rows[::-1], set(), 12))
        for r in one:
            start, moves = r['history'].split(' moves ')
            b = chess.Board(start)
            for m in moves.split():
                b.push_uci(m)
            self.assertEqual(b.fen(), r['fen'])
        two = N.select(rows, {N.fen4(one[0]['fen'])}, 12)
        self.assertEqual(two[:11], one[1:])
        with self.assertRaisesRegex(ValueError, 'COHORT_SIZE'):
            N.select(rows, set(), 31)

    def test_games_skip_setup_positions(self):
        text = '[White "A"]\n\n1. e4 e5 *\n\n[White "B"]\n[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"]\n\n1. e4 *\n'
        self.assertEqual(list(N.games(io.StringIO(text))), [('a', ['e2e4', 'e7e5'])])


if __name__ == '__main__':
    unittest.main()
