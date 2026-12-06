import unittest,json
from unittest.mock import patch
from contextlib import contextmanager
import chess,chess.engine
from c3x_assistant import analyze, summarize, prompt
from c3x_request_contracts import assistant_request
from c3x_analysis_application import AnalysisApplication

class Engine:
    def analyse(self,b,limit,multipv=1,root_moves=None,**kw):
        legal=list(b.legal_moves)
        first=root_moves or legal[:multipv]
        out=[]
        for m in first:
            q=b.copy();q.push(m);pv=[m]
            for _ in range(3):
                if q.is_game_over(claim_draw=False):break
                x=next(iter(q.legal_moves));pv.append(x);q.push(x)
            out.append({"pv":pv,"score":chess.engine.PovScore(chess.engine.Cp(20),b.turn),"depth":8,"nodes":100})
        return out

def rec(b,e,n):
    m=chess.Move.from_uci("e2e4")
    return {"uci":m.uci(),"san":b.san(m),"pv":["e2e4","e7e5","g1f3"],"cp":30,"mate":None,"bound":"none","depth":8,"nodes":100}

class AssistantTests(unittest.TestCase):
    def test_union_and_pv_reply(self):
        b=chess.Board();p={m.uci():1/20 for m in b.legal_moves}
        with patch("c3x_assistant.recommendation",rec):
            q=analyze(b,Engine(),policy=p,manual="d2d4")
        self.assertEqual(q["best"],"e2e4")
        self.assertEqual(len({x["uci"] for x in q["candidates"]}),len(q["candidates"]))
        self.assertIn("e7e5",[x["reply_uci"] for x in q["candidates"][0]["replies"]])
        self.assertTrue(any("직접 선택" in c["labels"] for c in q["candidates"]))
        self.assertIn("추천수는 e4",summarize(q))
        self.assertIn("증거 JSON",prompt(q,"왜?"))
        self.assertNotIn('"frames"',prompt(q))
    def test_invalid_request_before_engine(self):
        for d in ({"fen":chess.STARTING_FEN,"manual":"e2e5"},{"fen":chess.STARTING_FEN,"history":[],"nodes":1},{"fen":chess.STARTING_FEN,"url":"bad"}):
            with self.assertRaises(ValueError):assistant_request(json.dumps(d).encode())
    def test_model_failure_retains_evidence(self):
        class Sessions:
            @contextmanager
            def session(self):yield Engine(),{"engine_name":"fixture"}
        def fail(p):raise OSError("fixture")
        with patch("c3x_assistant.recommendation",rec):
            r=AnalysisApplication(Sessions(),language_model=fail).assistant(json.dumps({"fen":chess.STARTING_FEN}).encode())
        self.assertEqual(r["language_status"],"MODEL_UNAVAILABLE_DETERMINISTIC_RETAINED")
        self.assertIn("추천수는 e4",r["explanation"])
    def test_model_output_explicit_draft(self):
        class Sessions:
            @contextmanager
            def session(self):yield Engine(),{"engine_name":"fixture"}
        with patch("c3x_assistant.recommendation",rec):
            r=AnalysisApplication(Sessions(),language_model=lambda p:"fixture draft").assistant(json.dumps({"fen":chess.STARTING_FEN,"question":"왜?"}).encode())
        self.assertEqual(r["language_status"],"MODEL_DRAFT_UNVERIFIED")
        self.assertEqual(r["model_explanation"],"fixture draft")
if __name__=="__main__":unittest.main()
