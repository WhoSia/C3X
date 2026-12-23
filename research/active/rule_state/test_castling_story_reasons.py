import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "dynamics")]
import chess

import c3x_game_story as G
import c3x_reason_check as R
import story_reasons as S

FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
NO = {"yes": False}
REPLY = {"line": "worse", "ply": 1, "uci": "d2d4", "san": "d4", "side": "white", "moves": ["wPd2d4"], "status": "EXPLAINS", "strength": {"WINS": {"yes": True, "points": 1}, "THREATENS": NO}}
FOLLOW = {**REPLY, "line": "better", "ply": 2, "san": "Bc5", "side": "black", "moves": ["bBf8c5"], "strength": None}
SCENE = {"fen": FEN, "san": "f6", "best_other_san": "Nf6", "side": "흑", "kind": "MISTAKE", "outcome": {"mate_by": None}}


def ask(reasons, late, better="g8f6", status="SEPARATED"):
    report = {"status": status, "better": better, "lines": [["g8f6", "d2d3", "f8c5"], ["f7f6", "d2d4"]], "reasons": reasons}
    with mock.patch.object(R, "check", lambda *a, **k: report), mock.patch.object(R, "blocked_gaps", lambda make, fen, pair, moves, depths: late[tuple(moves)]):
        return G.reason_for(None, SCENE)


class ReasonForTests(unittest.TestCase):
    FULL = {(): [100, 100, 100]}

    def test_a_reason_must_hold_at_every_late_depth(self):
        r = ask({"REPLY": REPLY}, {**self.FULL, ("wPd2d4",): [50, 0, -20]})
        text = G.reason_words({**SCENE, "reason": r})
        self.assertIn("f6 뒤 상대의 응수 **d4**", text)
        self.assertIn("폰 하나만큼 더 얻고", text)
        for left in ([50, 60, 0], [0, None, 0]):
            r = ask({"REPLY": REPLY}, {**self.FULL, ("wPd2d4",): left})
            self.assertEqual((r["option"], G.reason_words({**SCENE, "reason": r})), (None, ""))
        self.assertFalse(G.holds_late([100, -5, 100], [0, -9, 0]))

    def test_the_next_reason_is_taken_when_the_first_fails(self):
        r = ask({"FOLLOW_UP": FOLLOW, "REPLY": REPLY}, {**self.FULL, ("wPd2d4",): [90] * 3, ("bBf8c5",): [0] * 3})
        self.assertEqual([t["late"] for t in r["tried"]], [False, True])
        self.assertIn("Nf6 뒤 이쪽의 2번째 수 **Bc5**", G.reason_words({**SCENE, "reason": r}))

    def test_nothing_is_said_against_the_story_or_within_noise(self):
        for kw in ({"better": "f7f6"}, {"status": "NOT_SEPARATED"}):
            self.assertEqual(G.reason_words({**SCENE, "reason": ask({"REPLY": REPLY}, {}, **kw)}), "")
        self.assertEqual(G.reason_words(SCENE), "")


def games(n=24, per=3, hits=1, control=False, against=0, extra=20):
    row = lambda i, g: {"reason": {"status": "SEPARATED", "same_order": not (i == 0 and g < against), "option": {"family": "REPLY"} if i < hits else None, "tried": [{"late": i < hits}], "controls": [control]}}
    return [{"scenes": 5, "errors": 4, "seconds": 60, "extra": extra, "rows": [row(i, g) for i in range(per)]} for g in range(n)]


class VerdictTests(unittest.TestCase):
    def status(self, gate=True, **kw):
        return S.analyze(games(**kw), {"engine": {"pass": gate}}, 200)["status"]

    def test_verdicts(self):
        self.assertEqual(self.status(), "OFFER")
        for kw in ({"hits": 0}, {"control": True}, {"against": 4}, {"extra": 91}):
            self.assertEqual(self.status(**kw), "KEEP_OUT")
        self.assertEqual((self.status(gate=False), self.status(n=13)), ("HOLD", "HOLD"))

    def test_control_stands_at_the_same_place_and_is_another_move(self):
        o = {"line_uci": ["f7f6"], "ply": 1, "moves": ["wPd2d4", "wPd3d4"], "family": "REPLY"}
        for key in range(20):
            moves = S.random_ban(SCENE, o, key)
            self.assertTrue(moves[0].startswith("w") and "wPd2d4" not in moves)

    def test_scenes_with_a_refuting_move_are_left_alone(self):
        self.assertTrue(S.used(SCENE))  # a scene without a refuting move has no such key
        self.assertFalse(S.used({**SCENE, "oversight": {"san": "d4"}}) or S.used({**SCENE, "kind": "SOUND"}) or S.used({**SCENE, "outcome": {"mate_by": "백"}}))


if __name__ == "__main__":
    unittest.main()
