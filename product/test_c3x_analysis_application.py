"""Application boundaries, no native engine needed for these contract tests."""
from contextlib import contextmanager
import json,sys,threading,unittest
from c3x_analysis_application import AnalysisApplication,NativeEngineSessions
from c3x_request_contracts import DEFAULT_FEN
from test_c3x_explain_two_moves import SimulatedEngine

def raw(obj):return json.dumps(obj).encode()
PAIR={"fen":DEFAULT_FEN,"move_a":"e2e4","move_b":"d2d4"}

FIXTURE_PROVENANCE={"fixture":True,"evaluation_mode":"classical","engine_name":"SimulatedEngine",
    "engine_binary_sha256":"test-only","nnue_sha256":None,"threads":1,"hash_mib":16,
    "source_commit_reference":"test-only","source_build_verified_by_this_call":False}

class FakeSessions:
    def __init__(self):self.opens=0;self.closes=0
    @contextmanager
    def session(self):
        self.opens+=1
        try:yield SimulatedEngine(),dict(FIXTURE_PROVENANCE)
        finally:self.closes+=1

class ApplicationTests(unittest.TestCase):
    def test_validation_before_engine_acquisition(self):
        s=FakeSessions();a=AnalysisApplication(s)
        routes=a.routes()
        invalid={"/api/study-plan":{"fen":DEFAULT_FEN,"candidate":"e2e5"},
                 "/api/study-game":{"pgn":"1. e4 *"},
                 "/api/compare-moves":{"fen":DEFAULT_FEN,"candidate_a":"e2e4","candidate_b":"e2e4"},
                 "/api/assistant":{"fen":DEFAULT_FEN,"manual":"e2e5"},
                 "/api/analyze":{**PAIR,"move_a":"e2e5"},
                 "/api/strategy":{**PAIR,"history":["e2e4"]},
                 "/api/mirror":{**PAIR,"history":[]},
                 "/api/rival":{"fen":DEFAULT_FEN,"played_uci":"e2e5"},
                 "/api/review":{"pgn":"bad","max_cards":0},
                 "/api/review/card":PAIR,"/api/review/plan":PAIR}
        for path,obj in invalid.items():
            with self.subTest(path=path),self.assertRaises(ValueError):
                routes[path].handler(raw(obj))
        self.assertEqual(s.opens,0)

    def test_pure_requests_and_provenance(self):
        s=FakeSessions();a=AnalysisApplication(s);routes=a.routes()
        self.assertEqual(len(routes),13)
        self.assertIn("/api/compare-moves",routes)
        self.assertEqual(len(routes["/api/legal"].handler(raw({"fen":DEFAULT_FEN}))["legal_moves"]),20)
        self.assertEqual(s.opens,0)
        r=a.analyze(raw(PAIR));self.assertEqual(r["engine_provenance"],FIXTURE_PROVENANCE)
        self.assertEqual((s.opens,s.closes),(1,1))

    def test_native_provider_cleanup_after_failure(self):
        events=[]
        @contextmanager
        def opener(path,timeout):
            events.append("open")
            try:yield object()
            finally:events.append("close")
        def conf(e,p,profile):
            events.append("configure");return {"test":True}
        s=NativeEngineSessions(sys.executable,{"mode":"classical"},opener=opener,configure=conf)
        with self.assertRaisesRegex(RuntimeError,"work"):
            with s.session():raise RuntimeError("work")
        with s.session() as (_,p):self.assertTrue(p["test"])
        self.assertEqual(events,["open","configure","close"]*2)

    def test_wrong_configuration_closes_and_releases(self):
        events=[]
        @contextmanager
        def opener(path,timeout):
            events.append("open")
            try:yield object()
            finally:events.append("close")
        def conf(*args):raise ValueError("wrong")
        s=NativeEngineSessions(sys.executable,{},opener=opener,configure=conf)
        for _ in range(2):
            with self.assertRaisesRegex(RuntimeError,"WRONG_ENGINE"):
                with s.session():self.fail("must not yield")
        self.assertEqual(events,["open","close"]*2)
if __name__=="__main__":unittest.main()
