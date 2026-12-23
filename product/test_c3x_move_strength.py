import unittest

import c3x_move_strength as W

FEN = "4k3/8/8/3b4/8/2N5/8/4K3 w - - 0 1"  # the bishop is loose
NO = {"yes": False}


def threat(**over):
    return {"yes": True, "uci": "c3d5", "san": "Nxd5", "fen": FEN, "blocked_cp": [10, 20, 10, 20], **over}


class WordsTests(unittest.TestCase):
    """The checks themselves are tested in research/active/rule_state/test_castling_why_strong.py."""

    def test_nothing_confirmed_says_nothing(self):
        self.assertEqual(W.words({"WINS": NO, "THREATENS": NO}), "")
        self.assertEqual(W.words({"WINS": {"yes": False, "points": -2}, "THREATENS": threat(yes=False)}), "")

    def test_material(self):
        self.assertIn("적어도 룩 하나 값만큼 더 얻고", W.words({"WINS": {"yes": True, "points": 5}, "THREATENS": NO}))
        self.assertIn("외통으로 끝납니다", W.words({"WINS": {"yes": True, "points": 97}, "THREATENS": NO}))

    def test_a_threat_is_an_example_not_the_reason(self):
        text = W.words({"WINS": NO, "THREATENS": threat()})
        self.assertIn("예를 들어 Nxd5", text)
        self.assertIn("지키는 기물이 없는 비숍을 잡습니다", text)
        self.assertIn("+15cp", text)

    def test_stops_is_not_said(self):
        self.assertEqual(W.words({"WINS": NO, "THREATENS": NO, "STOPS": threat()}), "")


if __name__ == "__main__":
    unittest.main()
