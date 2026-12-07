import unittest
from unittest.mock import patch
import chess
from c3x_assistant import analyze,summarize
from c3x_assistant_questions import answer_question
from c3x_strategic_digest import immediate,digest_candidate,compare_digest,observed_comparison
from test_c3x_assistant import Engine,rec

class StrategicDigestTests(unittest.TestCase):
    def test_immediate_pin(self):
        b=chess.Board("4k3/3n4/8/8/2B5/8/8/4K3 w - - 0 1")
        d=immediate(b,"c4b5")
        self.assertEqual(d["new_opponent_pins"],["d7:n"])
        self.assertEqual(d["material_delta"],0)
    def test_digest_and_questions(self):
        b=chess.Board()
        with patch("c3x_assistant.recommendation",rec):
            report=analyze(b,Engine(),manual="d2d4")
        a=report["candidates"][0]
        c=next(x for x in report["candidates"] if x["uci"]=="d2d4")
        self.assertEqual(a["strategic_digest"]["horizon"],4)
        self.assertEqual(a["strategic_digest"]["sampled_replies"],len(a["replies"]))
        self.assertEqual(compare_digest(a,c)["status"],"SHORT_LINE")
        d=observed_comparison(a,c)
        self.assertEqual(d["source"],"distinct_sampled_reply_lines")
        self.assertEqual([len(x) for x in d["witnesses"]],[4,4])
        for q in ("왜 e4인가요?","e4와 d4의 차이?","추천수의 계획은?","상대 e5에는?"):
            self.assertEqual(answer_question(report,q)["status"],"EVIDENCE_ANSWER",q)
        self.assertIn("착수 직후",summarize(report))
        self.assertEqual(answer_question(report,"왜 e5인가요?")["status"],"UNSUPPORTED_QUESTION")
    def test_terminal_and_promotion(self):
        b=chess.Board("7k/P7/8/8/8/8/8/6K1 w - - 0 1")
        self.assertEqual(immediate(b,"a7a8q")["promotion"],"퀸")
        b=chess.Board("7k/8/5KQ1/8/8/8/8/8 w - - 0 1")
        self.assertEqual(immediate(b,"g6g7")["outcome"],"1-0")
if __name__=="__main__":unittest.main()
