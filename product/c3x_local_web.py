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
import threading
from urllib.parse import urlsplit

import chess
import chess.engine

from c3x_explain_two_moves import (board_from_history, generate, make_markdown,
    verify_board_and_pair, evaluation_profile, configure_engine)
from c3x_depth_stability import depth_profile
from c3x_concept_contrast import contrast, markdown_append
from c3x_recursive_strategy import produce as produce_two_layer_strategy
from c3x_metamorphic_gap_audit import case_analysis as analyze_mirror_gap
from c3x_evidence_strategy_commentary import annotate as source_plan_commentary, markdown as strategy_markdown
from c3x_pgn_import import MAX_PGN_BYTES, parse_pgn_text
from c3x_rival_scout import select_distinct_rival
from c3x_game_review import review_game, build_card, MAX_CARDS
from c3x_plan_coach import produce as produce_plan_coach

SCHEMA = "c3x030-p3-local-interactive-product-v1"
MAX_POST_BYTES = 4096
MAX_PGN_REQUEST_BYTES = 2 * MAX_PGN_BYTES + 1024
DEFAULT_FEN = chess.STARTING_FEN
FRONTEND = Path(__file__).with_name("c3x_board.html")
ORIGIN_POLICY = "same-origin-localhost-only"


def legal_payload(fen, history=None):
    """Fresh legal move list with SAN from the exact current board."""
    if not isinstance(fen, str) or len(fen) > 160:
        raise ValueError("P3_BAD_FEN_LENGTH")
    try:
        board = board_from_history(fen, history)
    except (ValueError, TypeError) as exc:
        raise ValueError("P3_INVALID_FEN") from exc
    if not board.is_valid() or board.is_game_over(claim_draw=False):
        raise ValueError("P3_INVALID_OR_TERMINAL_BOARD")
    entries = sorted(
        ({"uci": move.uci(), "san": board.san(move)}
         for move in board.legal_moves),
        key=lambda item: item["uci"]
    )
    if not entries:
        raise ValueError("P3_EMPTY_LEGAL_MOVE_SET")
    return {"schema": SCHEMA, "fen": board.fen(en_passant="fen"),
            "turn": "white" if board.turn else "black", "legal_moves": entries,
            "history_ply_count": len(board.move_stack)}


def pgn_import_payload(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_PGN_REQUEST_BYTES:
        raise ValueError("P3_PGN_REQUEST_TOO_LARGE")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise ValueError("P3_PGN_MALFORMED_JSON") from exc
    if not isinstance(data, dict) or set(data) != {"pgn"} or not isinstance(data["pgn"], str):
        raise ValueError("P3_PGN_BAD_REQUEST")
    return parse_pgn_text(data["pgn"])


def rival_request_payload(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_POST_BYTES:
        raise ValueError("P3_REQUEST_TOO_LARGE")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise ValueError("P3_MALFORMED_JSON") from exc
    required = {"fen", "played_uci"}
    allowed = required | {"history", "scout_depth"}
    if not isinstance(data, dict) or not required.issubset(data) or set(data) - allowed:
        raise ValueError("P3_RIVAL_UNEXPECTED_REQUEST_FIELDS")
    if "scout_depth" in data and (type(data["scout_depth"]) is not int or data["scout_depth"] not in (9, 14, 18)):
        raise ValueError("P9_BAD_SCOUT_DEPTH")
    if not all(isinstance(data[k], str) for k in required):
        raise ValueError("P3_RIVAL_NONSTRING_INPUT")
    if len(data["fen"]) > 160 or len(data["played_uci"]) not in (4, 5):
        raise ValueError("P3_RIVAL_INPUT_LENGTH_LIMIT")
    if "history" in data and (not isinstance(data["history"], list)
            or len(data["history"]) > 400
            or any(not isinstance(x, str) or len(x) not in (4, 5) for x in data["history"])):
        raise ValueError("P3_BAD_HISTORY")
    return data


def request_payload(raw, *, allow_history=False, allow_analysis_profile=False):
    if not isinstance(raw, bytes) or len(raw) > MAX_POST_BYTES:
        raise ValueError("P3_REQUEST_TOO_LARGE")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise ValueError("P3_MALFORMED_JSON") from exc
    required={"fen", "move_a", "move_b"}
    optional = set()
    if allow_history:
        optional.add("history")
    if allow_analysis_profile:
        optional.add("analysis_profile")
    if not isinstance(data,dict) or not required.issubset(data) or set(data)-required-optional:
        raise ValueError("P3_UNEXPECTED_REQUEST_FIELDS")
    if "analysis_profile" in data and data["analysis_profile"] not in ("quick", "audit"):
        raise ValueError("P3_BAD_ANALYSIS_PROFILE")
    if not all(isinstance(data[k], str) for k in required):
        raise ValueError("P3_NONSTRING_INPUT")
    if len(data["fen"]) > 160 or any(len(data[k]) > 5 for k in ("move_a", "move_b")):
        raise ValueError("P3_INPUT_LENGTH_LIMIT")
    if "history" in data and (not isinstance(data["history"],list) or
                              len(data["history"])>400 or
                              any(not isinstance(x,str) or len(x) not in (4,5) for x in data["history"])):
        raise ValueError("P3_BAD_HISTORY")
    return data


def analyze_payload(payload, engine, provenance=None, analysis_profile="quick"):
    selected_profile = payload.get("analysis_profile", analysis_profile)
    depth_profile(selected_profile)
    original, a, b = verify_board_and_pair(board_from_history(payload["fen"],payload.get("history")),
                                            payload["move_a"], payload["move_b"])
    original_report = generate(original, a.uci(), b.uci(), engine, analysis_profile=selected_profile)
    if provenance is not None:
        original_report["engine_provenance"] = provenance
    concept_report = contrast(original, a.uci(), b.uci())
    if (original_report["input_fen"] != concept_report["source_original_fen"]
        or [r["move_uci"] for r in original_report["root_candidates"]]
           != concept_report["root_moves_uci"]):
        raise RuntimeError("P3_HOLD_P1_P2_RESULT_IDENTITY_MISMATCH")
    return {
        "schema": SCHEMA,
        "fen": original_report["input_fen"],
        "analysis_profile": selected_profile,
        "engine_report": original_report,
        "concept_report": concept_report,
        "learner_markdown": make_markdown(original_report) +
                            "\n\n" + markdown_append(concept_report),
        "evidence": {
            "native_stockfish": True,
            "rule_exact_chess_features": True,
            "independent_referee": False,
            "all_opponent_replies_judged": False,
            "source_engine_internal_causality_proven": False,
            "chesscom_user_benchmark_performed": False,
        },
    }


def create_handler(engine_path, evaluation_mode="classical", nnue_file=None, analysis_profile="quick"):
    depth_profile(analysis_profile)
    profile = evaluation_profile(evaluation_mode, nnue_file)
    engine_path = str(Path(engine_path).expanduser().resolve())
    if not Path(engine_path).is_file():
        raise ValueError("P3_STOCKFISH_BINARY_MISSING")
    # A lock protects against two simultaneous requests controlling one UCI engine.
    engine_mutex = threading.Lock()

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
            path = urlsplit(self.path)
            if path.path == "/" and not path.query:
                self._response(200, FRONTEND.read_bytes(), "text/html; charset=utf-8")
            elif path.path == "/review" and not path.query:
                self._response(200, FRONTEND.with_name("c3x_game_review.html").read_bytes(), "text/html; charset=utf-8")
            elif path.path == "/c3x_game_review.js" and not path.query:
                self._response(200, FRONTEND.with_name("c3x_game_review.js").read_bytes(), "text/javascript; charset=utf-8")
            elif path.path == "/c3x_review_brief.js" and not path.query:
                self._response(200, FRONTEND.with_name("c3x_review_brief.js").read_bytes(), "text/javascript; charset=utf-8")
            elif path.path == "/c3x_study_store.js" and not path.query:
                self._response(200, FRONTEND.with_name("c3x_study_store.js").read_bytes(), "text/javascript; charset=utf-8")
            elif path.path == "/api/health" and not path.query:
                self._json(200, {"schema": SCHEMA, "ready": True,
                                 "network_binding": "127.0.0.1",
                                 "evaluation_mode": profile["mode"],
                                 "analysis_profile": analysis_profile,
                                 "analysis_profiles_available": ["quick", "audit"],
                                 "nnue_sha256": profile["nnue_sha256"]})
            elif path.path == "/api/legal" and not path.query:
                try:
                    self._json(200, legal_payload(DEFAULT_FEN))
                except ValueError as exc:
                    self._json(422, {"error": str(exc)})
            elif path.path == "/c3x_board.js" and not path.query:
                self._response(200, FRONTEND.with_suffix(".js").read_bytes(),
                               "text/javascript; charset=utf-8")
            else:
                self._json(404, {"error": "P3_UNKNOWN_ROUTE"})

        def do_POST(self):
            path = urlsplit(self.path)
            if path.path not in ("/api/legal", "/api/pgn", "/api/rival", "/api/analyze", "/api/strategy", "/api/mirror", "/api/review", "/api/review/card", "/api/review/plan") or path.query:
                self._json(404, {"error": "P3_UNKNOWN_ROUTE"})
                return
            if not self._is_same_origin():
                self._json(403, {"error": "P3_FOREIGN_ORIGIN"})
                return
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                self._json(415, {"error": "P3_JSON_ONLY"})
                return
            try:
                declared_len = int(self.headers.get("Content-Length", "-1"))
            except ValueError:
                declared_len = -1
            max_len = MAX_PGN_REQUEST_BYTES if path.path in ("/api/pgn", "/api/review") else MAX_POST_BYTES
            if not 0 <= declared_len <= max_len:
                self.close_connection = True
                self._json(413, {"error": "P3_REQUEST_SIZE_LIMIT"})
                return
            raw = self.rfile.read(declared_len)
            try:
                if path.path == "/api/review/plan":
                    request = request_payload(raw, allow_history=True)
                    if "history" not in request:
                        raise ValueError("P10_HISTORY_REQUIRED")
                    board, a, b = verify_board_and_pair(board_from_history(request["fen"], request["history"]),
                                                        request["move_a"], request["move_b"])
                    with engine_mutex:
                        with chess.engine.SimpleEngine.popen_uci(engine_path, timeout=120) as engine:
                            provenance = configure_engine(engine, engine_path, profile)
                            report = produce_plan_coach(board, a.uci(), b.uci(), engine)
                            report["engine_provenance"] = provenance
                    self._json(200, report)
                    return
                if path.path == "/api/review/card":
                    request = request_payload(raw, allow_history=True, allow_analysis_profile=True)
                    if "history" not in request:
                        raise ValueError("P8_HISTORY_REQUIRED")
                    board, a, b = verify_board_and_pair(board_from_history(request["fen"], request["history"]),
                                                        request["move_a"], request["move_b"])
                    ply = len(board.move_stack) + 1
                    row = {"ply": ply, "display_label": f"{board.fullmove_number}{'.' if board.turn else '...'} {board.san(a)}",
                           "fen_before": board.fen(en_passant="fen"), "played_uci": a.uci(), "rival_uci": b.uci(),
                           "played_san": board.san(a), "rival_san": board.san(b)}
                    with engine_mutex:
                        with chess.engine.SimpleEngine.popen_uci(engine_path, timeout=120) as engine:
                            try:
                                provenance = configure_engine(engine, engine_path, profile)
                            except ValueError as exc:
                                raise RuntimeError("P3_HOLD_WRONG_ENGINE_OR_PROFILE") from exc
                            report = build_card(board, row, "USER_SELECTED", engine, provenance,
                                                profile=request.get("analysis_profile", "quick"))
                    self._json(200, report)
                    return
                if path.path == "/api/review":
                    request = json.loads(raw.decode("utf-8"))
                    if not isinstance(request, dict) or set(request) != {"pgn", "max_cards"}:
                        raise ValueError("P8_BAD_REQUEST")
                    if type(request["max_cards"]) is not int or not 1 <= request["max_cards"] <= MAX_CARDS:
                        raise ValueError("P8_BAD_CARD_LIMIT")
                    parse_pgn_text(request["pgn"])
                    with engine_mutex:
                        with chess.engine.SimpleEngine.popen_uci(engine_path, timeout=120) as engine:
                            try:
                                provenance = configure_engine(engine, engine_path, profile)
                            except ValueError as exc:
                                raise RuntimeError("P3_HOLD_WRONG_ENGINE_OR_PROFILE") from exc
                            report = review_game(request["pgn"], engine, provenance, max_cards=request["max_cards"])
                    self._json(200, report)
                    return
                if path.path == "/api/pgn":
                    self._json(200, pgn_import_payload(raw))
                    return
                if path.path == "/api/legal":
                    request = json.loads(raw.decode("utf-8"))
                    if not isinstance(request,dict) or "fen" not in request or set(request)-{"fen","history"}:
                        raise ValueError("P3_BAD_LEGAL_REQUEST")
                    if "history" in request and not isinstance(request["history"],list):
                        raise ValueError("P3_BAD_HISTORY")
                    report = legal_payload(request["fen"],request.get("history"))
                    self._json(200, report)
                elif path.path == "/api/rival":
                    request = rival_request_payload(raw)
                    board = board_from_history(request["fen"], request.get("history"))
                    try:
                        played = chess.Move.from_uci(request["played_uci"])
                    except ValueError as exc:
                        raise ValueError("P3_RIVAL_BAD_PLAYED_MOVE") from exc
                    if not board.is_valid() or board.is_game_over(claim_draw=False) or played not in board.legal_moves:
                        raise ValueError("P3_RIVAL_PLAYED_MOVE_NOT_LEGAL")
                    with engine_mutex:
                        with chess.engine.SimpleEngine.popen_uci(engine_path, timeout=120) as engine:
                            try:
                                provenance = configure_engine(engine, engine_path, profile)
                            except ValueError as exc:
                                raise RuntimeError("P3_HOLD_WRONG_ENGINE_OR_PROFILE") from exc
                            report = select_distinct_rival(board, played.uci(), engine, depth=request.get("scout_depth", 9))
                            report["fen"] = board.fen(en_passant="fen")
                            report["engine_provenance"] = provenance
                    self._json(200, report)
                    return
                else:
                    request = request_payload(raw, allow_history=path.path in ("/api/analyze", "/api/strategy"),
                                              allow_analysis_profile=path.path == "/api/analyze")
                    # Reject malformed / illegal requests before opening ANY
                    # native chess-engine process.
                    verified_board, _, _ = verify_board_and_pair(board_from_history(request["fen"],request.get("history")),
                                          request["move_a"], request["move_b"])
                    # Synchronous request is deliberately serialized by mutex.
                    # Do not return plausible synthetic results when UCI fails.
                    with engine_mutex:
                        with chess.engine.SimpleEngine.popen_uci(engine_path,
                                                                timeout=120) as engine:
                            try:
                                provenance = configure_engine(engine, engine_path, profile)
                            except ValueError as exc:
                                raise RuntimeError("P3_HOLD_WRONG_ENGINE_OR_PROFILE") from exc
                            if path.path == "/api/strategy":
                                report = produce_two_layer_strategy(
                                    verified_board, request["move_a"],
                                    request["move_b"], engine, k=2, depth=8)
                                report["evidence_verified_strategy_explanation"] = source_plan_commentary(report)
                                report["evidence_verified_strategy_markdown"] = strategy_markdown(report["evidence_verified_strategy_explanation"])
                            elif path.path == "/api/mirror":
                                report = analyze_mirror_gap(
                                    request["fen"], request["move_a"],
                                    request["move_b"], engine,
                                    case_id="user_selected_fen_local_not_frozen")
                            else:
                                report = analyze_payload(request, engine, provenance, analysis_profile)
                            report["engine_provenance"] = provenance
                    self._json(200, report)
            except (ValueError, UnicodeError, KeyError) as exc:
                self._json(422, {"error": str(exc)})
            except (chess.engine.EngineError, chess.engine.EngineTerminatedError,
                    TimeoutError, OSError, RuntimeError) as exc:
                self.log_error("P3 server actual engine failed: %s", str(exc))
                self._json(503, {"error": "P3_ACTUAL_ENGINE_UNAVAILABLE"})

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stockfish", required=True,
                        help="Local original Stockfish binary path")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--evaluation-mode",choices=("classical","nnue"),default="classical")
    parser.add_argument("--nnue-file",help="Exact pinned SF16 NNUE, required for nnue mode")
    parser.add_argument("--analysis-profile",choices=("quick","audit"),default="quick")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        raise ValueError("P3_INVALID_LOCAL_PORT")
    with ThreadingHTTPServer(("127.0.0.1", args.port),
                             create_handler(args.stockfish,args.evaluation_mode,args.nnue_file,args.analysis_profile)) as server:
        print("C3X_P3_LOCAL_WEB_READY http://127.0.0.1:" + str(args.port),
              flush=True)
        server.serve_forever(poll_interval=0.2)


if __name__ == "__main__":
    main()
