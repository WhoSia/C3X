"""Truth of a move that is missing once, against full play written separately."""
import random
import unittest

import chess

import c3x_reason_check as R
import kpk_reasons as K
import kpk_truth as T
import two_lines as L


def value(board, skip=None):
    """White's result by the table, one ply by hand; skip: a move not allowed now."""
    got = []
    for m in board.legal_moves:
        if skip and set(R.option_moves(board, m)) & set(skip):
            continue
        board.push(m)
        queen = bool(board.pieces(chess.QUEEN, True))
        got.append(1 if queen and board.turn else T.table().value(board))
        board.pop()
    return (max if board.turn else min)(got) if got else None


class OnceTests(unittest.TestCase):
    def test_against_a_second_way_of_counting(self):
        rng, seen = random.Random(1), {True: 0, False: 0}
        K.PER_SIDE = 40
        for item in K.pairs():
            a, b = item["pair"]
            board = chess.Board(item["fen"]); board.push_uci(b)
            for reply in rng.sample(list(board.legal_moves), min(3, board.legal_moves.count())):
                codes = R.option_moves(board, reply)
                left = value(board, codes)
                expected = left is not None and left == T.result(item["fen"], a)
                self.assertEqual(L.once(item["fen"], a, b, "REPLY", codes, []), expected)
                seen[expected] += 1
        self.assertGreater(min(seen.values()), 10)

    def test_follow_up_by_hand(self):
        """After a winning 1.Ke6 Kf8 a follow-up is needed once only if no other move wins there."""
        fen = "4k3/8/8/3KP3/8/8/8/8 w - - 0 1"
        self.assertEqual([T.result(fen, m) for m in ("d5e6", "d5e4")], [1, 0])
        line = ["d5e6", "e8f8"]
        board = chess.Board(fen); [board.push_uci(m) for m in line]
        winning = [m for m in board.legal_moves if (board.push(m), T.table().value(board), board.pop())[1]]
        for m in board.legal_moves:
            alone = winning == [m]
            self.assertEqual(L.once(fen, "d5e6", "d5e4", "FOLLOW_UP", R.option_moves(board, m), line), alone)
        self.assertTrue(winning)


if __name__ == "__main__":
    unittest.main()
