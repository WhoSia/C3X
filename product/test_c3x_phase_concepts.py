import functools
import json
import unittest

import chess
import c3x_claim_guard as guard
import c3x_commentary_taxonomy as tax
import c3x_idea_coverage as audit
import c3x_phase_concepts as phase
import c3x_polywdl_bridge as bridge


def facts(fen, san):
    board = chess.Board(fen)
    return phase.facts(board, board.parse_san(san))


M2 = next(c for c in audit.CASES if c[0] == "M2")


class PhaseFactTests(unittest.TestCase):
    def test_opposition_only_when_gained_and_control(self):
        fen = "8/8/8/4k3/8/3K4/8/8 w - - 0 1"
        self.assertEqual(facts(fen, "Ke3")["opposition_facts"], ["opposition_gained"])
        self.assertEqual(facts(fen, "Kc3")["opposition_facts"], [])

    def test_king_activity_and_control(self):
        fen = "4k3/8/8/3p4/8/8/8/4K3 w - - 0 1"
        self.assertEqual(facts(fen, "Ke2")["king_activity_facts"], ["king_nearer_to_centre", "king_nearer_to_pawn"])
        self.assertEqual(facts(fen, "Kd1")["king_activity_facts"], [])
        self.assertEqual(facts("4k3/8/8/3p4/8/8/8/R3K2R w KQ - 0 1", "O-O")["king_activity_facts"], [])

    def test_promotion_timing_and_control(self):
        self.assertEqual(facts("7k/P7/8/8/8/8/8/4K3 w - - 0 1", "a8=Q+")["promotion_facts"], ["promotes_now"])
        far = facts("7k/8/8/P7/8/8/8/4K3 w - - 0 1", "Ke2")["promotion_facts"]
        self.assertEqual(far, ["passed_pawn_outside_enemy_king_square"])
        self.assertEqual(facts("1k6/8/8/P7/8/8/8/4K3 w - - 0 1", "Ke2")["promotion_facts"],
                         ["passed_pawn_inside_enemy_king_square"])
        self.assertEqual(facts("r6k/8/8/P7/8/8/8/4K3 w - - 0 1", "Ke2")["promotion_facts"], [])

    def test_weakness_and_lever_with_controls(self):
        got = facts("4k3/p7/8/p7/8/8/8/R3K3 w - - 0 1", "Ra4")["weakness_facts"]
        self.assertEqual(got, ["attacks_doubled_pawn", "attacks_isolated_pawn"])
        self.assertEqual(facts("4k3/pp6/8/8/8/8/8/R3K3 w - - 0 1", "Ra6")["weakness_facts"], [])
        self.assertEqual(facts(M2[2], "e4")["pawn_lever_facts"], ["creates_pawn_lever"])
        self.assertEqual(facts(M2[2], "a3")["pawn_lever_facts"], [])

    def test_facts_are_pure_and_json(self):
        board = chess.Board(M2[2])
        before = board.fen()
        first = phase.facts(board, board.parse_san("e4"))
        self.assertEqual(before, board.fen())
        self.assertEqual(first, phase.facts(board, board.parse_san("e4")))
        json.dumps(first, allow_nan=False)


class PhaseTrackTests(unittest.TestCase):
    def evidence(self, **pv):
        ev = facts(M2[2], "e4")
        if pv:
            ev["plan_pv"] = dict({"track": bridge.ENGINE_TRACK, "plies": ["e3e4", "d5e4", "f3e5"]}, **pv)
        return ev

    def test_track_names_match_claim_guard_and_taxonomy_untouched(self):
        self.assertEqual(bridge.ENGINE_TRACK, guard.POLYWDL_ENGINE_TRACK)
        self.assertEqual(bridge.BOOK_TRACK, guard.POLYWDL_BOOK_TRACK)
        self.assertEqual(len(tax.TAXONOMY), 9)
        self.assertFalse(set(phase.NEEDS) & set(tax.TAXONOMY))
        self.assertTrue(all(v == bridge.ENGINE_TRACK for k, v in phase.NEEDS.items() if k.endswith("_plan")))

    def test_plan_counts_only_from_pinned_sf(self):
        for concept in ("multi_move_plan", "pawn_break_plan"):
            self.assertEqual(phase.classify(concept, self.evidence(track="pinned_sf"))["status"], "agree")
            self.assertEqual(phase.classify(concept, self.evidence())["reason"], "MISSING_PINNED_SF_PLAN")
            for track in (bridge.CLOUD_TRACK, bridge.BOOK_TRACK):
                got = phase.classify(concept, self.evidence(track=track))
                self.assertEqual((got["status"], got["reason"]), ("unverified", "TRACK_CONFUSION"))

    def test_plan_negative_controls(self):
        self.assertEqual(phase.classify("multi_move_plan", self.evidence(plies=["e3e4", "d5e4"]))["status"], "disagree")
        self.assertEqual(phase.classify("multi_move_plan", self.evidence(plies=["a2a3", "a7a6", "a3a4"]))["status"], "disagree")
        no_lever = facts(M2[2], "a3")
        no_lever["plan_pv"] = {"track": "pinned_sf", "plies": ["a2a3", "a7a6", "a3a4"]}
        self.assertEqual(phase.classify("pawn_break_plan", no_lever)["reason"], "NO_PAWN_LEVER")
        self.assertEqual(phase.classify("multi_move_plan", no_lever)["status"], "agree")

    def test_bad_inputs_raise(self):
        for bad in (("king_safety", {}), ("opposition", []), ("multi_move_plan", {"plan_pv": {"plies": "x"}})):
            with self.assertRaises(ValueError):
                phase.classify(*bad)


@functools.lru_cache(maxsize=None)
def _tree(king, pawn, black_to_move, depth=0):
    """Game tree, own king ignored: True when the enemy king captures or blocks the pawn."""
    if depth > 7:
        return False
    if black_to_move:
        return any(q == pawn or q == pawn + 8 or _tree(q, pawn, False, depth + 1)
                   for q in chess.SquareSet(chess.BB_KING_ATTACKS[king]))
    pushes = [pawn + 8] + ([pawn + 16] if chess.square_rank(pawn) == 1 and pawn + 8 != king and pawn + 16 != king else [])
    return all(chess.square_rank(n) != 7 and _tree(king, n, True, depth + 1) for n in pushes)


def _oracle_caught(king, pawn):
    return _tree(king, pawn, True)


def _race(king, pawn, rule=None):
    if king == pawn:
        return None
    board = chess.Board(None)
    board.set_piece_at(pawn, chess.Piece(chess.PAWN, chess.WHITE))
    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(king, chess.Piece(chess.KING, chess.BLACK))
    move = chess.Move(chess.H1, chess.G1)
    if not board.is_valid() or move not in board.legal_moves:
        return None
    board.push(move)
    if not board.is_valid():
        return None
    board.pop()
    return phase.facts(board, move)["promotion_facts"]


class NewFactTests(unittest.TestCase):
    def test_backward_pawn_positive_and_controls(self):
        base = "6k1/8/3p4/2p5/4P3/8/8/R3K3 w - - 0 1"
        self.assertEqual(facts(base, "Rd1")["weakness_facts"], ["attacks_backward_pawn"])
        supported = "6k1/2p5/3p4/8/4P3/8/8/R3K3 w - - 0 1"
        self.assertEqual(facts(supported, "Rd1")["weakness_facts"], [])
        stop_free = "6k1/8/3p4/2p5/8/8/8/R3K3 w - - 0 1"
        self.assertEqual(facts(stop_free, "Rd1")["weakness_facts"], [])
        self.assertEqual(phase.classify("weakness_exploitation", facts(base, "Rd1"))["status"], "agree")

    def test_pawn_race_matches_explicit_timing_search(self):
        checked = 0
        for pawn in (chess.D2, chess.D3, chess.D5, chess.D6):
            for king in chess.SQUARES:
                got = _race(king, pawn)
                if got is None:
                    continue
                checked += 1
                inside = "passed_pawn_inside_enemy_king_square" in got
                outside = "passed_pawn_outside_enemy_king_square" in got
                self.assertNotEqual(inside, outside, (chess.square_name(king), chess.square_name(pawn)))
                self.assertEqual(inside, _oracle_caught(king, pawn), (chess.square_name(king), chess.square_name(pawn)))
        self.assertGreater(checked, 150)

    def test_wrong_rule_is_rejected_by_the_oracle(self):
        wrong = [k for k in chess.SQUARES if _race(k, chess.D2) is not None
                 and (chess.square_distance(k, chess.D8) <= 5) != _oracle_caught(k, chess.D2)]
        self.assertTrue(wrong)


if __name__ == "__main__":
    unittest.main()
