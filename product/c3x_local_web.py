#!/usr/bin/env python3
"""C3X 0.30/P3 — loopback-only interactive chess analysis HTTP adapter.

Reuses P1 real Stockfish forced-root search and P2 rule-based CCC concepts.
No remote endpoints, API keys, subprocess command construction or network
dependencies. The binding address is intentionally FIXED to loopback.

The historical C3X research causal proof is still HOLD; this is a local
interactive product prototype, not the original CCC learned model.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit

import chess
import chess.engine

from c3x_explain_two_moves import evaluation_profile
from c3x_depth_stability import depth_profile
# Legacy public imports retained for callers and existing tests.
from c3x_request_contracts import (SCHEMA, DEFAULT_FEN, MAX_POST_BYTES,
    MAX_PGN_REQUEST_BYTES, legal_payload, request_payload, rival_request_payload, pgn_import_payload)
from c3x_analysis_application import AnalysisApplication, NativeEngineSessions, analyze_payload

FRONTEND = Path(__file__).with_name("c3x_board.html")
ORIGIN_POLICY = "same-origin-localhost-only"
STATIC_ASSETS = {
    "/assistant":("c3x_assistant.html","text/html; charset=utf-8"),
    "/c3x_assistant.js":("c3x_assistant.js","text/javascript; charset=utf-8"),
    "/story":("c3x_story.html","text/html; charset=utf-8"),
    "/c3x_story.js":("c3x_story.js","text/javascript; charset=utf-8"),
    "/":("c3x_board.html","text/html; charset=utf-8"),
    "/review":("c3x_game_review.html","text/html; charset=utf-8"),
    "/c3x_board.js":("c3x_board.js","text/javascript; charset=utf-8"),
    "/c3x_game_review.js":("c3x_game_review.js","text/javascript; charset=utf-8"),
    "/c3x_review_brief.js":("c3x_review_brief.js","text/javascript; charset=utf-8"),
    "/c3x_study_store.js":("c3x_study_store.js","text/javascript; charset=utf-8"),
    "/c3x_recall.js":("c3x_recall.js","text/javascript; charset=utf-8"),
}


def create_handler(engine_path, evaluation_mode="classical", nnue_file=None, analysis_profile="quick", *, maia_checkpoint=None, ollama_model=None, ollama_port=11434, reason_engine=None):
    """Composition root; local transport does not own chess use cases."""
    from c3x_runtime import build_application
    application, profile = build_application(engine_path, evaluation_mode, nnue_file,
        analysis_profile, maia_checkpoint=maia_checkpoint, ollama_model=ollama_model,
        ollama_port=ollama_port, reason_engine=reason_engine)
    return create_http_handler(application, profile, analysis_profile)


def create_http_handler(application,profile,analysis_profile="quick"):
    routes=application.routes()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _response(self, status, body, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'self'; "
                             "style-src 'self' 'unsafe-inline'; "
                             "connect-src 'self'; img-src 'self' data:; "
                             "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status, obj):
            self._response(status,
                           json.dumps(obj, ensure_ascii=False,
                                      allow_nan=False).encode("utf-8"),
                           "application/json; charset=utf-8")

        def _is_same_origin(self):
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            host = self.headers.get("Host", "")
            return host in ("127.0.0.1:" + str(self.server.server_port),
                            "localhost:" + str(self.server.server_port)) and origin == "http://" + host

        def do_GET(self):
            path=urlsplit(self.path)
            if not path.query and path.path in STATIC_ASSETS:
                name,kind=STATIC_ASSETS[path.path]
                self._response(200,FRONTEND.with_name(name).read_bytes(),kind)
            elif path.path=="/api/health" and not path.query:
                self._json(200,{"schema":SCHEMA,"ready":True,
                    "network_binding":"127.0.0.1","evaluation_mode":profile["mode"],
                    "analysis_profile":analysis_profile,"analysis_profiles_available":["quick","audit"],
                    "nnue_sha256":profile["nnue_sha256"]})
            elif path.path=="/api/legal" and not path.query:
                try:
                    self._json(200,legal_payload(DEFAULT_FEN))
                except ValueError as exc:
                    self._json(422,{"error":str(exc)})
            else:
                self._json(404,{"error":"P3_UNKNOWN_ROUTE"})

        def _reject_unread(self,status,error):
            # Avoid interpreting an unread POST body as the next HTTP request.
            self.close_connection=True
            self._json(status,{"error":error})

        def do_POST(self):
            path=urlsplit(self.path)
            route=routes.get(path.path)
            if route is None or path.query:
                self._reject_unread(404,"P3_UNKNOWN_ROUTE")
                return
            if not self._is_same_origin():
                self._reject_unread(403,"P3_FOREIGN_ORIGIN")
                return
            if self.headers.get("Content-Type","").split(";")[0].strip().lower()!="application/json":
                self._reject_unread(415,"P3_JSON_ONLY")
                return
            try:
                declared_len=int(self.headers.get("Content-Length","-1"))
            except ValueError:
                declared_len=-1
            if not 0<=declared_len<=route.max_bytes:
                self._reject_unread(413,"P3_REQUEST_SIZE_LIMIT")
                return
            raw=self.rfile.read(declared_len)
            if len(raw)!=declared_len:
                self._reject_unread(400,"P3_INCOMPLETE_REQUEST_BODY")
                return
            try:
                self._json(200,route.handler(raw))
            except (ValueError,UnicodeError,KeyError) as exc:
                self._json(422,{"error":str(exc)})
            except (chess.engine.EngineError,chess.engine.EngineTerminatedError,
                    TimeoutError,OSError,RuntimeError) as exc:
                self.log_error("P3 server actual engine failed: %s",str(exc))
                self._json(503,{"error":"P3_ACTUAL_ENGINE_UNAVAILABLE"})

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stockfish", required=True,
                        help="Local original Stockfish binary path")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--evaluation-mode",choices=("classical","nnue"),default="classical")
    parser.add_argument("--nnue-file",help="Exact pinned SF16 NNUE, required for nnue mode")
    parser.add_argument("--analysis-profile",choices=("quick","audit"),default="quick")
    parser.add_argument("--reason-engine",help="Stockfish 16 from build_castling_engine.py for /story; default: --stockfish")
    parser.add_argument("--maia-checkpoint",help="Optional pinned Maia3-5m checkpoint")
    parser.add_argument("--ollama-model",help="Optional local Ollama model name")
    parser.add_argument("--ollama-port",type=int,default=11434)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        raise ValueError("P3_INVALID_LOCAL_PORT")
    with ThreadingHTTPServer(("127.0.0.1", args.port),
                             create_handler(args.stockfish,args.evaluation_mode,args.nnue_file,args.analysis_profile,maia_checkpoint=args.maia_checkpoint,ollama_model=args.ollama_model,ollama_port=args.ollama_port,reason_engine=args.reason_engine)) as server:
        print("C3X_P3_LOCAL_WEB_READY http://127.0.0.1:" + str(args.port),
              flush=True)
        server.serve_forever(poll_interval=0.2)


if __name__ == "__main__":
    main()
