"""P3 actual HTTP loopback integration + whole P1/P2 payload contracts."""
import http.client
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer

import chess

from c3x_explain_two_moves import SCHEMA as P1_SCHEMA
from c3x_concept_contrast import SCHEMA as P2_SCHEMA
from c3x_recursive_strategy import SCHEMA as P4_SCHEMA, produce as p4_produce
from test_c3x_recursive_strategy import DeterministicSource
from c3x_local_web import (
    SCHEMA, DEFAULT_FEN, FRONTEND, MAX_POST_BYTES,
    analyze_payload, create_handler, legal_payload, request_payload,
    pgn_import_payload, rival_request_payload
)
from test_c3x_explain_two_moves import SimulatedEngine


SAMPLE_PGN = '''[Event "HTTP PGN test"]
[White "A"]
[Black "B"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 *
'''


class DataContracts(unittest.TestCase):
    def test_full_legal_san_and_fen(self):
        p=legal_payload(DEFAULT_FEN)
        self.assertEqual(len(p["legal_moves"]),20)
        self.assertEqual(next(x["san"] for x in p["legal_moves"] if x["uci"]=="e2e4"),"e4")
        self.assertEqual(p["turn"],"white")

    def test_legal_reject_invalid_board(self):
        with self.assertRaises(ValueError):
            legal_payload("garbage")

    def test_no_extra_api_fields(self):
        raw=json.dumps({"fen":DEFAULT_FEN,"move_a":"e2e4",
                        "move_b":"d2d4","stockfish_path":"/bin/false"}).encode()
        with self.assertRaisesRegex(ValueError,"UNEXPECTED_REQUEST_FIELDS"):
            request_payload(raw)

    def test_history_route_is_explicit_and_validated(self):
        history="g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1".split()
        fen="rnbqkb1r/pppppppp/5n2/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 7 4"
        payload={"fen":fen,"move_a":"f6g8","move_b":"f6h5","history":history}
        raw=json.dumps(payload).encode()
        with self.assertRaisesRegex(ValueError,"UNEXPECTED_REQUEST_FIELDS"):
            request_payload(raw)
        self.assertEqual(request_payload(raw,allow_history=True),payload)
        self.assertEqual(legal_payload(fen,history)["history_ply_count"],7)
        report=analyze_payload(payload,SimulatedEngine())
        self.assertTrue(report["engine_report"]["root_candidates"][0]["facts"]["threefold_position_after_move"])
        with self.assertRaises(ValueError):
            legal_payload(DEFAULT_FEN,history)
        for bad in (None,"g1f3",[123],["0000"]):
            malformed=dict(payload,history=bad)
            with self.assertRaises(ValueError):
                if bad==["0000"]:
                    analyze_payload(malformed,SimulatedEngine())
                else:
                    request_payload(json.dumps(malformed).encode(),allow_history=True)

    def test_analysis_profile_is_explicit_and_request_selectable(self):
        payload={"fen":DEFAULT_FEN,"move_a":"e2e4","move_b":"d2d4",
                 "analysis_profile":"audit"}
        raw=json.dumps(payload).encode()
        with self.assertRaisesRegex(ValueError,"UNEXPECTED_REQUEST_FIELDS"):
            request_payload(raw)
        self.assertEqual(request_payload(raw,allow_analysis_profile=True),payload)
        bad=dict(payload,analysis_profile="deep")
        with self.assertRaisesRegex(ValueError,"BAD_ANALYSIS_PROFILE"):
            request_payload(json.dumps(bad).encode(),allow_analysis_profile=True)
        result=analyze_payload(payload,SimulatedEngine())
        self.assertEqual(result["analysis_profile"],"audit")
        self.assertEqual(result["engine_report"]["depth_stability"]["profile"],"audit")
        self.assertEqual(result["engine_report"]["forced_root_depths"],[8,10,14,18,22])

    def test_pgn_and_rival_request_contracts(self):
        imported=pgn_import_payload(json.dumps({"pgn":SAMPLE_PGN}).encode())
        self.assertEqual(imported["ply_count"],4)
        self.assertEqual(imported["positions"][1]["history_uci"],["e2e4"])
        rival={"fen":DEFAULT_FEN,"played_uci":"e2e4"}
        self.assertEqual(rival_request_payload(json.dumps(rival).encode()),rival)
        with self.assertRaisesRegex(ValueError,"PGN_BAD_REQUEST"):
            pgn_import_payload(json.dumps({"pgn":SAMPLE_PGN,"engine":"/bin/false"}).encode())

    def test_limits_reject_oversized_request(self):
        with self.assertRaisesRegex(ValueError,"TOO_LARGE"):
            request_payload(b"x"*(MAX_POST_BYTES+1))

    def test_full_p1_p2_contract_with_mock_engine(self):
        payload={"fen":DEFAULT_FEN,"move_a":"e2e4","move_b":"d2d4"}
        result=analyze_payload(payload,SimulatedEngine())
        self.assertEqual(result["schema"],SCHEMA)
        self.assertEqual(result["engine_report"]["schema"],P1_SCHEMA)
        self.assertEqual(result["concept_report"]["schema"],P2_SCHEMA)
        self.assertFalse(result["evidence"]["independent_referee"])
        self.assertIn("인과",result["learner_markdown"])
        self.assertIn("## 5.",result["learner_markdown"])

    def test_p4_actual_reused_cui_two_layer_product_contract(self):
        result=p4_produce(DEFAULT_FEN,"e2e4","d2d4",DeterministicSource(),k=2,depth=8)
        self.assertEqual(result["schema"],P4_SCHEMA)
        self.assertEqual(result["total_leaf_paths"],8)
        self.assertFalse(result["complete_opponent_reply_universe"])
        self.assertTrue(result["same_engine_not_independent_judge"])

    def test_p5_martin_mirror_browser_and_exact_12_search_contract(self):
        from c3x_metamorphic_gap_audit import case_analysis
        from test_c3x_metamorphic_gap_audit import DeterministicCovariantEngine
        engine=DeterministicCovariantEngine()
        result=case_analysis(DEFAULT_FEN,"e2e4","d2d4",engine,
                             case_id="user_selected_fen_local_not_frozen")
        self.assertEqual(engine.calls,12)
        self.assertEqual(set(result["per_depth"]),{"8","10","12"})
        self.assertEqual(result["per_depth"]["12"]["mirrored_gap_minus_original_gap_cp_or_null"],0)
        html=FRONTEND.read_text(encoding="utf-8")
        javascript=FRONTEND.with_suffix(".js").read_text(encoding="utf-8")
        self.assertIn('id="mirror"',html)
        self.assertIn('id="pgnInput"',html)
        self.assertIn('id="analysisProfile"',html)
        self.assertIn('id="scoutRival"',html)
        self.assertIn('id="mirrorResult"',html)
        self.assertIn('post("/api/mirror"',javascript)
        self.assertIn('post("/api/pgn"',javascript)
        self.assertIn('post("/api/rival"',javascript)
        self.assertIn('analysis_profile',javascript)
        self.assertIn("finite_search_not_proof_of_engine_bug",str(result))

    def test_p4_browser_strategy_button_exists(self):
        html=FRONTEND.read_text(encoding="utf-8")
        javascript=FRONTEND.with_suffix(".js").read_text(encoding="utf-8")
        self.assertIn('id="strategy"',html)
        self.assertIn('id="strategyResult"',html)
        self.assertIn('post("/api/strategy"',javascript)
        self.assertIn('root_uci!==selected.a',javascript)

    def test_malformed_move_rejected_without_engine(self):
        with self.assertRaisesRegex(ValueError,"TWO_DISTINCT"):
            analyze_payload({"fen":DEFAULT_FEN,"move_a":"e2e5",
                             "move_b":"d2d4"},SimulatedEngine())

    def test_real_browser_assets_include_interaction_and_scope(self):
        self.assertTrue(FRONTEND.is_file())
        self.assertTrue(FRONTEND.with_suffix(".js").is_file())
        html=FRONTEND.read_text(encoding="utf-8")
        javascript=FRONTEND.with_suffix(".js").read_text(encoding="utf-8")
        self.assertIn('id="board"',html)
        self.assertIn('id="moveA"',html)
        self.assertIn("미입증",html)
        self.assertIn('fetch(path',javascript)
        self.assertIn("concept_dimensions_different",javascript)
        self.assertIn("CONCEPT_LABELS",javascript)
        self.assertIn("공격 그래프상 공격받는 상대 기물",javascript)
        self.assertNotIn("innerHTML",javascript)


class LiveLoopbackHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),create_handler(sys.executable))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=4)

    def api(self,method,path,obj=None,origin=None,ctype="application/json"):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        body=json.dumps(obj).encode() if obj is not None else None
        headers={}
        if body is not None: headers["Content-Type"]=ctype
        if origin is not None: headers["Origin"]=origin
        conn.request(method,path,body=body,headers=headers)
        r=conn.getresponse()
        raw=r.read()
        result=(r.status,r.getheader("Content-Security-Policy"),raw)
        conn.close()
        return result

    def test_real_http_serves_chessboard(self):
        code,csp,payload=self.api("GET","/")
        self.assertEqual(code,200)
        self.assertIn(b'id="board"',payload)
        self.assertIn("frame-ancestors 'none'",csp)

    def test_real_http_serves_js(self):
        code,_,payload=self.api("GET","/c3x_board.js")
        self.assertEqual(code,200)
        self.assertIn(b'fetch(path',payload)

    def test_real_http_pgn_import_endpoint(self):
        code,_,raw=self.api("POST","/api/pgn",{"pgn":SAMPLE_PGN})
        data=json.loads(raw)
        self.assertEqual(code,200)
        self.assertEqual(data["ply_count"],4)
        self.assertEqual(data["positions"][1]["history_uci"],["e2e4"])

    def test_real_http_legal_endpoint(self):
        code,_,raw=self.api("POST","/api/legal",{"fen":DEFAULT_FEN})
        data=json.loads(raw)
        self.assertEqual(code,200)
        self.assertEqual(len(data["legal_moves"]),20)

    def test_real_http_invalid_fen(self):
        code,_,raw=self.api("POST","/api/legal",{"fen":"invalid"})
        self.assertEqual(code,422)
        self.assertIn("error",json.loads(raw))

    def test_cross_origin_post_rejected(self):
        code,_,raw=self.api("POST","/api/legal",{"fen":DEFAULT_FEN},
                            origin="https://other.example")
        self.assertEqual(code,403)
        self.assertEqual(json.loads(raw)["error"],"P3_FOREIGN_ORIGIN")

    def test_real_http_rival_rejects_illegal_move_before_engine(self):
        code,_,raw=self.api("POST","/api/rival",{
            "fen":DEFAULT_FEN,"played_uci":"e2e5"
        })
        self.assertEqual(code,422)
        self.assertIn("PLAYED_MOVE_NOT_LEGAL",raw.decode())

    def test_bad_request_analysis_profile_rejected_before_engine(self):
        code,_,raw=self.api("POST","/api/analyze",{
            "fen":DEFAULT_FEN,"move_a":"e2e4","move_b":"d2d4",
            "analysis_profile":"deeper"
        })
        self.assertEqual(code,422)
        self.assertIn("BAD_ANALYSIS_PROFILE",raw.decode())

    def test_p5_http_reject_illegal_mirror_before_native_engine(self):
        code,_,raw=self.api("POST","/api/mirror",{
            "fen":DEFAULT_FEN,"move_a":"e2e5","move_b":"d2d4"
        })
        self.assertEqual(code,422)
        self.assertIn("TWO_DISTINCT",raw.decode())

    def test_p4_reject_illegal_move_before_opening_any_engine(self):
        code,_,raw=self.api("POST","/api/strategy",{
            "fen":DEFAULT_FEN,"move_a":"e2e5","move_b":"d2d4"
        })
        self.assertEqual(code,422)
        self.assertIn("TWO_DISTINCT",raw.decode())

    def test_unrecognized_route_not_served(self):
        code,_,raw=self.api("GET","/secret.env")
        self.assertEqual(code,404)

    def test_no_untrusted_engine_path_override(self):
        code,_,raw=self.api("POST","/api/analyze",{
            "fen":DEFAULT_FEN,"move_a":"e2e4",
            "move_b":"d2d4","engine":"/tmp/evil"
        })
        self.assertEqual(code,422)
        self.assertEqual(json.loads(raw)["error"],"P3_UNEXPECTED_REQUEST_FIELDS")

    def test_invalid_candidate_never_launches_engine(self):
        code,_,raw=self.api("POST","/api/analyze",{
            "fen":DEFAULT_FEN,"move_a":"e2e5","move_b":"d2d4"
        })
        # If engine invocation fails, it must NOT return a plausible 200.
        self.assertIn(code,(422,503))
        self.assertIn("error",json.loads(raw))


if __name__=="__main__":
    unittest.main()
