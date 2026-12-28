import json
import os
import unittest

import chess

import c3x_game_story as S
import c3x_scene_facts as F

LEGAL_TRAP = "1. e4 e5 2. Nf3 d6 3. Bc4 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0"


def facts(fen, uci):
    b = chess.Board(fen)
    m = chess.Move.from_uci(uci)
    found = F.motifs(b, m)
    return {name for name, _ in found}, F.tell(b, m, found)


class FactTests(unittest.TestCase):
    def test_motifs(self):
        evergreen = "1r2k1r1/pbpp1p1p/1b3P2/8/8/B1PB1q2/P4PPP/3R2K1 w - - 0 21".replace("1r2k1r1/pbpp1p1p", "1r4r1/pbpk1p1p")
        self.assertIn("DOUBLE_CHECK", facts(evergreen, "d3f5")[0])
        names, words = facts("4k3/8/8/3N4/8/8/8/q3K2r w - - 0 1".replace("q3K2r", "4K3").replace("4k3/8", "r3k3/8"), "d5c7")
        self.assertIn("FORK", names)
        self.assertEqual(words, "e8 킹과 a8 룩을 함께 공격합니다")
        self.assertIn("DISCOVERED_CHECK", facts("4k3/8/8/8/4N3/8/8/4R1K1 w - - 0 1", "e4c5")[0])
        self.assertIn("PIN", facts("4k3/8/2n5/8/8/8/4B3/4K3 w - - 0 1", "e2b5")[0])
        self.assertEqual(facts("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", "a1a8")[1], "외통")

    def test_a_defended_equal_target_is_no_fork_and_a_plain_move_says_nothing(self):
        self.assertEqual(facts("4k3/8/1p3p2/2n3n1/8/8/4N3/4K3 w - - 0 1", "e2f4"), (set(), None))

    def test_settled_line_does_not_stop_inside_an_exchange(self):
        b = chess.Board("4k3/8/3p4/4p3/3P4/8/8/4K3 w - - 0 1")
        self.assertEqual(F.settle(b, ["d4e5", "d6e5", "e1e2"], 1), ["d4e5"])
        self.assertEqual(F.settle(b, ["d4e5", "d6e5", "e1e2"], 2), ["d4e5", "d6e5"])
        self.assertEqual(F.outcome(b, ["d4e5", "d6e5"], True), {"mate_by": None, "draw": False, "material": 0, "end": -1})

    def test_shape_differences_have_a_direction(self):
        whole, broken = chess.Board("4k3/pp6/8/8/8/8/PP6/4K3 w - - 0 1"), chess.Board("4k3/pp6/8/8/8/P7/P7/4K3 w - - 0 1")
        self.assertEqual(F.shape_words(broken, whole, True), ["백에게 겹친 폰이 생깁니다", "백에게 외톨이 폰이 2개 더 생깁니다"])
        self.assertEqual(F.shape_words(whole, broken, True), [])

    def test_an_open_file_is_not_a_priced_difference(self):
        shut = chess.Board("4k3/p6p/8/8/8/8/P6P/R3K3 w - - 0 1")
        opened = chess.Board("4k3/3p3p/8/8/8/8/3P3P/R3K3 w - - 0 1")
        self.assertEqual((F.shape_words(shut, opened, True), F.shape_words(opened, shut, False)), ([], []))

    def test_the_bishop_pair_is_a_difference_on_a_full_and_on_an_empty_board(self):
        for rest in ("/pppppppp/8/8/8/8/PPPPPPPP/", "/p7/8/8/8/8/P7/"):
            knight, pair = (chess.Board(f"4k3{rest}{white} w - - 0 1") for white in ("2B1K1N1", "2B1KB2"))
            self.assertEqual(F.shape_words(knight, pair, True), ["백이 비숍 쌍을 잃습니다"])
            self.assertEqual(F.shape_words(knight, pair, False), [])
            self.assertEqual(F.shape_words(pair, knight, False), ["백이 비숍 쌍을 유지합니다"])

    def test_particles(self):
        self.assertEqual([F.with_(w, "을", "를") for w in ("룩", "나이트", "폰 하나", "퀸")], ["룩을", "나이트를", "폰 하나를", "퀸을"])


class TellingTests(unittest.TestCase):
    def scene(self, **k):
        base = {"number": "6...", "side": "흑", "san": "Bxd1", "kind": "MISTAKE", "standing": [], "value_cp": -1000, "best_cp": 0, "end_cp": -1000, "other_end_cp": 0, "late": False, "recapture": False, "takes": "퀸", "does": None,
                "outcome": {"mate_by": "백", "draw": False, "material": 9, "end": 9}, "other_outcome": {"mate_by": None, "draw": False, "material": 0, "end": 0}, "gift": None, "line_san": "6...Bxd1 7.Bxf7+ Ke7 8.Nd5#", "other_san": "6...dxe5",
                "oversight": {"san": "Bxf7+", "ply": 1, "tactic": None, "before": "6...Bxd1"}, "point": None, "key": None, "shape": [], "pull_until": 5, "loss_cp": 900, "best_other_san": "dxe5",
                "threat": None, "trap": None, "plan": {"moves": [], "mate": False, "gain": 0}, "shallow_san": "6...Bxd1 7.Nxd1", "found": True, "other_way": False, "reply_san": "Bxf7+", "hidden_until": None}
        return S.tell_scene({**base, **k})

    def test_mistake(self):
        text = self.scene()
        for part in ("승부를 바꾼 실수", "퀸을 잡는 수입니다", "깊이 5까지는", "**Bxf7+**가 있습니다", "백이 외통으로 이깁니다", "dxe5였다면", "그대로 찾아냈습니다"):
            self.assertIn(part, text)

    def test_a_refutation_says_what_it_prepares(self):
        o = {"san": "Rg5", "ply": 1, "tactic": None, "before": "22.Qc1", "purpose": {"kind": "THREAT", "san": "Rxg2+"}, "purpose_text": "다음에 Rxg2+를 노립니다"}
        self.assertIn("**Rg5**가 있습니다. 다음에 Rxg2+를 노립니다. 6...", self.scene(oversight=o))
        self.assertNotIn("노립니다", self.scene(oversight={**o, "purpose": {"kind": None}, "purpose_text": None}))
        key = {"san": "23...Rxg2+", "tactic": "체크입니다"}
        self.assertNotIn("결정타는", self.scene(oversight=o, key=key))
        self.assertIn("결정타는", self.scene(oversight={**o, "purpose": {"kind": None}}, key=key))
        # Not confirmed often enough: 13 asked, 15 required.
        won = {**o, "purpose": {"kind": "TAKES"}, "purpose_text": "나이트를 잡고 기물이 남습니다"}
        self.assertNotIn("기물이 남습니다", self.scene(oversight=won))

    def test_material_and_evaluation_do_not_contradict(self):
        for end, words in ((3, "재료는 흑이 기물 하나 값만큼 앞서지만 백이 이기는 국면입니다"), (-3, "재료는 백이 기물 하나 값만큼 앞서고 이기는 국면입니다"), (0, "재료는 같고 백이 이기는 국면입니다")):
            self.assertIn(words, self.scene(outcome={"mate_by": None, "draw": False, "material": 0, "end": end}))

    def test_the_end_is_described_by_the_end(self):
        """The verdict used to be copied from the start of the line."""
        level = {"mate_by": None, "draw": False, "material": 0, "end": 0}
        text = self.scene(outcome=level, end_cp=-20)
        self.assertIn("까지 가면 재료는 같고 팽팽한 국면입니다. 다만 수를 둔 시점의 평가로는 백이 이기는 국면이었습니다", text)
        self.assertNotIn("다만", self.scene(outcome=level))
        # A few centipawns across a border are no contradiction.
        self.assertNotIn("다만", self.scene(outcome=level, value_cp=-210, end_cp=-190))
        self.assertIn("무승부입니다", self.scene(outcome={**level, "draw": True}, end_cp=None))
        self.assertIn("형세는 확인하지 못했습니다", self.scene(outcome=level, end_cp=None))

    def test_end_value_is_seen_from_the_mover_and_only_when_undecided(self):
        import unittest.mock as mock
        b, out = chess.Board(), F.outcome(chess.Board(), ["e2e4"], True)
        with mock.patch.object(S.M, "curve", lambda e, board, moves, depth: {depth: (70, [])}):
            self.assertEqual([S.end_value(None, b, x, out) for x in (["e2e4"], ["e2e4", "e7e5"])], [-70, 70])
            self.assertIsNone(S.end_value(None, b, ["e2e4"], {**out, "draw": True}))

    def test_a_scene_that_contradicts_itself_is_read_again_once(self):
        import unittest.mock as mock
        b = chess.Board()
        rows = [{"index": i, "kind": "MISTAKE", "loss_cp": 500 - i, "value_cp": 0, "best_other_cp": 400, "pull_until": None, "number": "1."} for i in range(2)]
        # The first move's better line ends lost; the second is consistent.
        made = lambda make, board, r, *_: {"index": r["index"], "kind": r["kind"], "value_cp": 0, "end_cp": 0, "best_cp": 400, "other_end_cp": -900 if r["index"] == 0 else 390}
        calls = []

        def lost(make, board, r, correct):
            calls.append((r["index"], correct))
            return {**r, "kind": "MISTAKE" if r["index"] else "ALREADY_LOST", "reread": True}
        with mock.patch.object(S, "scene", made), mock.patch.object(S, "deepen", lost):
            self.assertEqual([s["index"] for s in S.choose(None, rows, [b, b], ["e2e4", "e7e5"], 5)], [1])
        self.assertEqual((calls, rows[0]["kind"]), ([(0, True), (1, True)], "ALREADY_LOST"))
        # Still contradictory at depth 20: told with the reservation, no loop.
        rows[0].update(kind="MISTAKE", reread=False)
        with mock.patch.object(S, "scene", made), mock.patch.object(S, "deepen", lambda make, board, r, correct: {**r, "reread": True}):
            self.assertEqual([s["index"] for s in S.choose(None, rows, [b, b], ["e2e4", "e7e5"], 5)], [0, 1])

    def test_errors_are_not_pushed_out_by_deep_looking_moves(self):
        b = chess.Board()
        row = lambda i, kind, loss=0, hidden=None, point=None: {"index": i, "kind": kind, "loss_cp": loss, "hidden_until": hidden, "point": point, "value_cp": 0, "best_other_cp": 0,
                                                                "pull_until": None, "move": "e2e4", "deep_line": ["e2e4"], "other_line": ["d2d4"]}
        rows = [row(i, "SOUND", hidden=9) for i in range(9)] + [row(i, "SOUND", hidden=3 + i - 9, point={"ply": 2}) for i in range(9, 13)]
        rows += [row(13, "MISTAKE", 90), row(14, "INACCURACY", 60), row(15, "ALREADY_LOST", 300)]
        chosen = {r["index"] for r in S.ranking(rows, [b] * 16, 7)}
        # Two good moves with a named point, both errors, and nothing to fill up.
        self.assertEqual(chosen, {11, 12, 13, 14})
        rows += [row(i, "MISTAKE", 100 + i) for i in range(16, 26)]
        chosen = [r["kind"] for r in S.ranking(rows, [b] * 26, 7)]
        self.assertEqual((len(chosen), chosen.count("MISTAKE")), (7, 5))
        self.assertEqual([r["index"] for r in S.ranking(rows, [b] * 26, 1)], [25])

    def test_an_inaccuracy_is_told_as_a_small_error(self):
        text = self.telling(kind="INACCURACY", loss_cp=60, value_cp=-60, end_cp=-60, oversight=None, outcome={"mate_by": None, "draw": False, "material": 0, "end": 0})
        self.assertIn("— 아쉬운 수", text)
        # Two lines that end alike are not recited as if they explained anything.
        self.assertIn("엔진은 dxe5 쪽을 약 60cp 더 좋게 봅니다", text)
        self.assertNotIn("dxe5였다면", text)
        self.assertIn("Bc4에는 Nxe4가 걸립니다", self.telling(kind="INACCURACY", loss_cp=60, value_cp=-60, end_cp=-60, oversight=None, runs_into="Bc4에는 Nxe4가 걸립니다.",
                                                                outcome={"mate_by": None, "draw": False, "material": 0, "end": 0}))

    telling = scene

    def test_a_sound_move_is_read_again_only_if_it_contradicts_itself(self):
        import unittest.mock as mock
        b, calls = chess.Board(), []
        rows = [{"index": i, "kind": "SOUND", "hidden_until": 9, "move": "e2e4", "deep_line": ["e2e4"], "other_line": ["d2d4"], "value_cp": 0, "best_other_cp": 0, "point": {"ply": 2}} for i in range(2)]
        made = lambda make, board, r, *_: {"index": r["index"], "kind": "SOUND", "value_cp": 0, "end_cp": 500 * r["index"], "best_cp": 0, "other_end_cp": 0}
        deep = lambda make, board, r, correct: calls.append(r["index"]) or {**r, "reread": True}
        with mock.patch.object(S, "scene", made), mock.patch.object(S, "deepen", deep):
            self.assertEqual(len(S.choose(None, rows, [b, b], ["e2e4", "e7e5"], 5)), 2)
        self.assertEqual(calls, [1])

    def test_rereading_can_withdraw_a_mistake(self):
        import contextlib
        import unittest.mock as mock
        b, scores = chess.Board(), {"own": -900, "other": -950}
        make = lambda codes=(): contextlib.nullcontext((None, None))
        curve = lambda e, board, moves, depth: {d: (scores["own" if len(moves) == 1 else "other"], ["e2e4" if len(moves) == 1 else "d2d4", "e7e5"]) for d in range(1, depth + 1)}
        r = {"move": "e2e4", "kind": "MISTAKE", "deep_line": ["e2e4"], "value_cp": -900, "best_other_cp": 400}
        with mock.patch.object(S.M, "curve", curve):
            self.assertEqual(S.deepen(make, b, r, correct=True)["kind"], "SOUND")
            self.assertIs(S.deepen(make, b, r), r)
            scores["other"] = -500
            got = S.deepen(make, b, r, correct=True)
        self.assertEqual((got["kind"], got["best_other_cp"], got["reread"]), ("ALREADY_LOST", -500, True))
        # A mistake that stays one was not hidden from the first reading.
        scores["other"], sound = 0, {**r, "kind": "SOUND"}
        with mock.patch.object(S.M, "curve", curve):
            self.assertEqual([S.deepen(make, b, x, correct=True)["late"] for x in (r, sound)], [False, True])

    def test_draws_at_the_end_of_a_line(self):
        shuffle = chess.Board()
        for m in ["g1f3", "g8f6", "f3g1", "f6g8"] * 2:
            shuffle.push_uci(m)
        self.assertTrue(F.outcome(shuffle, [], True)["draw"])
        shuffle.pop()
        self.assertTrue(F.outcome(shuffle, ["f6g8"], True)["draw"])
        self.assertFalse(F.outcome(shuffle.copy(stack=False), ["f6g8"], True)["draw"])
        self.assertTrue(F.outcome(chess.Board("k7/8/1Q6/8/8/8/8/K7 w - - 0 1"), ["b6c7"], True)["draw"])

    def test_the_only_reply_is_said_before_the_better_move(self):
        only = "상대는 바로 Rg5로 받아야 합니다. 다른 수로 받으면 이득의 절반 이상이 사라집니다"
        text = self.scene(only=only)
        self.assertIn(only, text)
        self.assertLess(text.index(only), text.index("였다면") if "였다면" in text else text.index("이었다면"))
        self.assertNotIn("받아야 합니다", self.scene(only=None))

    def test_what_let_the_reply_in_is_said_after_its_name_and_before_the_only_reply(self):
        old, only = "이 수를 두기 전에는 Rg5가 통하지 않았습니다. b3의 나이트가 g5를 지키고 있었습니다", "상대는 바로 Rg5로 받아야 합니다"
        text = self.scene(let_in=old, only=only)
        self.assertLess(text.index("있습니다."), text.index(old))
        self.assertLess(text.index(old), text.index(only))
        self.assertNotIn("통하지 않았", self.scene(let_in=None))

    def test_what_was_right_is_said_before_the_better_move(self):
        half = "c3에서 잡는 것은 맞지만 폰이 아니라 퀸이어야 합니다"
        text = self.scene(half=half)
        self.assertLess(text.index(half), text.index("였다면"))
        self.assertNotIn("맞지만", self.scene(half=None))
        same = {"mate_by": None, "draw": False, "material": 0, "end": 0}
        self.assertIn(half, self.scene(half=half, oversight=None, outcome=same, other_outcome=same, value_cp=-100, end_cp=-100, best_cp=0, other_end_cp=0))

    def test_missed_chance_and_unknown(self):
        self.assertIn("기회를 놓쳤습니다", self.scene(found=False, reply_san="Kxd1"))
        self.assertNotIn("실전에서", self.scene(found=None))
        self.assertIn("다른 길인 Kxd1로 응징", self.scene(found=False, other_way=True, reply_san="Kxd1"))

    def test_background_is_told_once(self):
        said = set()
        k = {"number": "1.", "standing": ["백의 킹이 아직 가운데(e1)에 있습니다"]}
        base = self.scene.__func__
        import unittest.mock as mock
        with mock.patch.object(S, "tell_scene", lambda s, _=None, real=S.tell_scene: real(s, said)):
            first, second = base(self, **k), base(self, **k)
        self.assertEqual([x.count("가운데") for x in (first, second)], [1, 0])

    def test_grabbing_a_hanging_piece_is_no_plan(self):
        self.assertFalse(S.worth_telling({"moves": ["Bxd1", "dxe5"], "mate": False, "gain": 10}))
        self.assertTrue(S.worth_telling({"moves": ["h5", "hxg6"], "mate": False, "gain": 5}))
        self.assertFalse(S.worth_telling({"moves": ["Kh1"], "mate": False, "gain": 0}))

    def test_punished(self):
        line = ["a", "b", "c", "d"]
        self.assertEqual([S.punished(line, x, 3) for x in (["b", "c", "d"], ["x"], ["b", "c", "x"], ["b", "x"], ["b"])], [True, False, False, None, None])

    def test_later_positions_can_contradict_a_score(self):
        rows = [{"kind": "SOUND", "value_cp": 50}, {"kind": "SOUND", "value_cp": 40, "best_other_cp": 0}, {"kind": "SOUND", "value_cp": -700, "best_other_cp": -400}]
        self.assertTrue(S.contradicted(rows, 0))
        rows[2]["best_other_cp"] = 0
        self.assertFalse(S.contradicted(rows, 0))

    def test_request(self):
        self.assertEqual(S.request(b'{"pgn": "x"}'), {"pgn": "x", "scenes": 7})
        for bad in (b"[]", b'{"pgn": 1}', b'{"pgn": "x", "path": "y"}'):
            with self.assertRaisesRegex(ValueError, "STORY_REQUEST"):
                S.request(bad)


class ApplicationTests(unittest.TestCase):
    def app(self, engine):
        from c3x_analysis_application import AnalysisApplication
        return AnalysisApplication(None, reason_engine=engine)

    def test_story_needs_an_engine(self):
        with self.assertRaisesRegex(ValueError, "REASON_ENGINE_REQUIRED"):
            self.app(None).story(json.dumps({"pgn": LEGAL_TRAP}).encode())

    @unittest.skipUnless(os.environ.get("C3X_STOCKFISH"), "C3X_STOCKFISH unset: HOLD")
    def test_stock_engine_is_refused(self):
        with self.assertRaisesRegex(ValueError, "CANNOT_BLOCK"):
            self.app(os.environ["C3X_STOCKFISH"]).story(json.dumps({"pgn": LEGAL_TRAP}).encode())

    @unittest.skipUnless(os.environ.get("C3X_CASTLING_ENGINE"), "C3X_CASTLING_ENGINE unset: HOLD")
    def test_legal_trap_through_the_shared_harness(self):
        from c3x_harness import ChessStudyHarness
        r = ChessStudyHarness(self.app(os.environ["C3X_CASTLING_ENGINE"])).tell_game(LEGAL_TRAP, 3)
        fatal = next(s for s in r["scenes"] if s["san"] == "Bxd1")
        self.assertEqual((fatal["oversight"]["san"], fatal["outcome"]["mate_by"], fatal["found"]), ("Nd5#", "백", True))
        self.assertEqual(fatal["frames"][-1]["san"][-1], "#")
        self.assertIn("흑의 패착은 **5...Bxd1**", r["learner_markdown"])
        self.assertNotIn("moves", r)


if __name__ == "__main__":
    unittest.main()
