import unittest
from c3x_assistant_questions import answer_question

class QuestionTests(unittest.TestCase):
    def setUp(self):
        self.report = {"policy_available": False, "candidates": [
            {"san":"e4","legal_replies":20,"replies":[{},{}],"labels":["추천"],"human_probability":None}]}
    def test_blank(self):
        self.assertEqual(answer_question(self.report,"  ")["status"],"NO_QUESTION")
    def test_coverage(self):
        a=answer_question(self.report,"상대 응수 몇 개 조사했나요?")
        self.assertEqual(a["status"],"EVIDENCE_ANSWER")
        self.assertIn("20개 중 2개",a["text"])
    def test_unavailable(self):
        self.assertEqual(answer_question(self.report,"Maia는 어떤 수를 추천하나요?")["status"],"EVIDENCE_UNAVAILABLE")
    def test_maia_top(self):
        self.report["policy_available"]=True
        self.report["candidates"] += [
            {"san":"d4","labels":["Maia 후보"],"human_probability":.3},
            {"san":"Nf3","labels":["Maia 후보"],"human_probability":.4}]
        self.assertIn("Nf3 (40.0%)",answer_question(self.report,"마이아는 무슨 수를 선택하나요?")["text"])
    def test_unsupported_and_multiple_intents(self):
        for q in ("왜 e4가 최선인가?", "상대 응수 몇 개 조사했나요? 왜 e4인가?"):
            self.assertEqual(answer_question(self.report,q)["status"],"UNSUPPORTED_QUESTION")

if __name__ == "__main__":
    unittest.main()
