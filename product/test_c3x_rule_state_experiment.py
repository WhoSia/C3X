import unittest
from research.active.rule_state.native_c3x_rule_state_experiment import run_experiment, _validate

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
LINE = ["d2d4", "d7d5", "c2c4", "e7e6", "b1c3", "g8f6"]
MOVES = set(LINE + ["e2e4", "d2d4", "b2b4", "g1f3", "e2e3"])

class FakeMove:
    def __init__(self, token):
        self.token = token
    def uci(self):
        return self.token
    def __eq__(self, other):
        return isinstance(other, FakeMove) and self.token == other.token
    def __hash__(self):
        return hash(self.token)

class FakeBoard:
    def __init__(self, fen):
        self.fields = fen.split()
        self.turn = self.fields[1] == "w"
        self.move_stack = []
    def is_valid(self):
        return len(self.fields) == 6
    def castling_xfen(self):
        return self.fields[2]
    def is_game_over(self, claim_draw=False):
        return False
    @property
    def legal_moves(self):
        return [FakeMove(x) for x in MOVES]
    def parse_uci(self, token):
        if token not in MOVES:
            raise ValueError("ILLEGAL")
        return FakeMove(token)
    def san(self, move):
        return move.uci()
    def push(self, move):
        self.move_stack.append(move.uci())
        self.turn = not self.turn
        self.fields[1] = "w" if self.turn else "b"
    def copy(self, stack=True):
        b = FakeBoard(" ".join(self.fields))
        b.turn = self.turn
        b.move_stack = list(self.move_stack) if stack else []
        return b
    def fen(self, en_passant="fen"):
        return " ".join(self.fields)

class FakeLimit:
    def __init__(self, depth):
        self.depth = depth

class FakeScore:
    def __init__(self, cp, turn):
        self.cp, self.turn = cp, turn
    def pov(self, turn):
        return self if turn == self.turn else FakeScore(-self.cp, turn)
    def score(self):
        return self.cp
    def mate(self):
        return None

class FakeEngine:
    def __init__(self, incomplete=False, bounded=False):
        self.games = []
        self.calls = []
        self.incomplete = incomplete
        self.bounded = bounded
    def analyse(self, board, limit, *, root_moves, game, info, multipv=1):
        self.games.append(game)
        candidate = None if root_moves is None else root_moves[0].uci()
        rights = board.castling_xfen()
        probe = bool(board.move_stack)
        if probe:
            best = "g1f3" if rights == "KQkq" else "b2b4"
            cp = {"b2b4": 10 if rights == "KQkq" else 30,
                  "g1f3": 20, "e2e3": 15}.get(candidate or best, 0)
        else:
            best = "e2e4" if rights == "KQkq" else "d2d4"
            cp = {"e2e4": 30 if rights == "KQkq" else 5,
                  "d2d4": 10 if rights == "KQkq" else 15}.get(candidate or best, 0)
        pv_move = candidate or best
        depth = limit.depth - 1 if self.incomplete and len(self.calls) == 2 else limit.depth
        self.calls.append({"fen": board.fen(), "candidate": candidate, "depth": depth,
                           "probe": probe, "rights": rights, "multipv": multipv})
        if multipv > 1:
            moves = ((["g1f3", "b2b4", "e2e3"] if rights == "KQkq" else ["b2b4", "g1f3", "e2e3"])
                     if probe else
                     (["e2e4", "d2d4", "b2b4"] if rights == "KQkq" else ["d2d4", "e2e4", "g1f3"]))
            return [{"multipv": rank, "depth": depth, "seldepth": depth + 3,
                     "nodes": 12345 // rank, "nps": 100000, "time": 0.2,
                     "hashfull": 1, "tbhits": 0, "lowerbound": self.bounded,
                     "upperbound": False, "pv": [FakeMove(move)],
                     "score": FakeScore(cp if rank == 1 else cp - 5 * (rank - 1), board.turn)}
                    for rank, move in enumerate(moves[:multipv], 1)]
        return {"depth": depth, "seldepth": depth + 3, "nodes": 12345,
                "nps": 100000, "time": 0.2, "hashfull": 1, "tbhits": 0,
                "lowerbound": self.bounded, "upperbound": False,
                "pv": [FakeMove(pv_move)],
                "score": FakeScore(cp, board.turn)}

DATA = {
    "fen": START, "rights_a": "KQkq", "rights_b": "-",
    "candidates": ["e2e4", "d2d4"], "depth": 75, "repeats": 1,
    "continuation_probes": [{
        "id": "qgd_b4", "line": LINE,
        "candidates": ["b2b4", "g1f3", "e2e3"], "depth": 32,
    }],
}

class RuleStateExperimentTests(unittest.TestCase):
    def test_native_matrix_detects_root_and_continuation_reversals(self):
        engine = FakeEngine()
        result = run_experiment(DATA, engine, {"engine_name": "Stockfish 20 dev",
            "engine_binary_sha256": "a" * 64, "evaluation_mode": "engine-default",
            "threads": 1, "hash_mib": 256},
            board_factory=FakeBoard, limit_factory=FakeLimit, info_all=31)
        root = result["summary"]["per_repeat"][0]
        self.assertEqual(root["worlds"]["A"]["unrestricted"]["best_move"], "e2e4")
        self.assertEqual(root["worlds"]["B"]["unrestricted"]["best_move"], "d2d4")
        pair = root["pairwise_forced_gaps"][0]
        self.assertEqual((pair["gap_A_cp"], pair["gap_B_cp"]), (20, -10))
        self.assertTrue(pair["strict_preference_reversal"])
        self.assertTrue(root["unrestricted_best_moves_follow_candidate_order"])
        self.assertEqual(result["state_contrast_inputs"][0]["status"], "READY")
        probe = result["continuation_probes"][0]
        self.assertEqual(probe["prefix_san"], LINE)
        self.assertTrue(probe["position_identity_except_rights"])
        self.assertEqual(probe["rights_after"], {"A": "KQkq", "B": "-"})
        b4 = next(x for x in probe["summary"]["per_repeat"][0]["pairwise_forced_gaps"]
                  if x["candidate_a"] == "b2b4" and x["candidate_b"] == "g1f3")
        self.assertEqual((b4["gap_A_cp"], b4["gap_B_cp"]), (-10, 10))
        self.assertTrue(b4["strict_preference_reversal"])
        self.assertEqual(probe["state_contrast_inputs"][0]["status"], "READY")
        self.assertEqual(len(engine.calls), 14)
        self.assertEqual(len({id(x) for x in engine.games}), len(engine.games))

    def test_root_multipv_three_is_preserved_and_forced_searches_stay_single(self):
        engine = FakeEngine()
        result = run_experiment(DATA, engine, {"engine_name": "Stockfish 20 dev"},
            board_factory=FakeBoard, limit_factory=FakeLimit, info_all=31, root_multipv=3)
        root = result["summary"]["per_repeat"][0]
        self.assertEqual(root["worlds"]["A"]["unrestricted"]["multipv_requested"], 3)
        self.assertTrue(root["worlds"]["A"]["unrestricted"]["multipv_complete"])
        self.assertEqual([x["best_move"] for x in root["worlds"]["A"]["unrestricted"]["multipv_lines"]],
                         ["e2e4", "d2d4", "b2b4"])
        self.assertEqual([x["best_move"] for x in root["worlds"]["B"]["unrestricted"]["multipv_lines"]],
                         ["d2d4", "e2e4", "g1f3"])
        self.assertEqual(result["search_policy"]["root_multipv"], 3)
        self.assertTrue(all(x["multipv"] == 3 for x in engine.calls if x["candidate"] is None))
        self.assertTrue(all(x["multipv"] == 1 for x in engine.calls if x["candidate"] is not None))

    def test_incomplete_depth_withholds_numeric_conclusion(self):
        result = run_experiment(DATA, FakeEngine(incomplete=True), {},
            board_factory=FakeBoard, limit_factory=FakeLimit, info_all=31)
        self.assertIsNone(result["summary"]["per_repeat"][0]["pairwise_forced_gaps"][0]["gap_A_cp"])
        self.assertEqual(result["state_contrast_inputs"][0]["status"], "HOLD_NONFINITE_OR_INCOMPLETE")

    def test_bound_scores_withhold_numeric_conclusion(self):
        result = run_experiment(DATA, FakeEngine(bounded=True), {},
            board_factory=FakeBoard, limit_factory=FakeLimit, info_all=31)
        self.assertIsNone(result["summary"]["per_repeat"][0]["pairwise_forced_gaps"][0]["gap_B_cp"])
        self.assertEqual(result["state_contrast_inputs"][0]["status"], "HOLD_NONFINITE_OR_INCOMPLETE")

    def test_optional_strategy_tree_contract_is_bounded(self):
        data=dict(DATA)
        probe=dict(DATA["continuation_probes"][0])
        probe["strategy_tree"]={"candidates":["b2b4","g1f3"],"k":2,"depth":8}
        data["continuation_probes"]=[probe]
        normalized=_validate(data)[4][0]
        self.assertEqual(normalized["strategy_tree"],
                         {"candidates":["b2b4","g1f3"],"k":2,"depth":8})
        probe["strategy_tree"]={"candidates":["b2b4","g1f3"],"k":4,"depth":8}
        with self.assertRaisesRegex(ValueError,"STRATEGY_TREE_K"):
            _validate(data)

    def test_bad_candidate_and_bad_probe_rejected(self):
        bad = dict(DATA, candidates=["e2e4", "e2e4"])
        with self.assertRaisesRegex(ValueError, "CANDIDATES"):
            _validate(bad)
        bad = dict(DATA, continuation_probes=[{"id": "bad", "line": ["e2e"],
                                               "candidates": ["b2b4", "g1f3"]}])
        with self.assertRaisesRegex(ValueError, "PROBE_LINE"):
            _validate(bad)

if __name__ == "__main__":
    unittest.main()
