"""Transport input validation. No engine process ownership."""
import json
import chess
from c3x_explain_two_moves import board_from_history
from c3x_pgn_import import MAX_PGN_BYTES, parse_pgn_text
from c3x_game_review import MAX_CARDS

SCHEMA = "c3x030-p3-local-interactive-product-v1"
MAX_POST_BYTES = 4096
MAX_PGN_REQUEST_BYTES = 2 * MAX_PGN_BYTES + 1024
DEFAULT_FEN = chess.STARTING_FEN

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



def legal_request(raw):
    request = json.loads(raw.decode("utf-8"))
    if not isinstance(request,dict) or "fen" not in request or set(request)-{"fen","history"}:
        raise ValueError("P3_BAD_LEGAL_REQUEST")
    if "history" in request and not isinstance(request["history"],list):
        raise ValueError("P3_BAD_HISTORY")
    return legal_payload(request["fen"],request.get("history"))


def review_request(raw):
    request = json.loads(raw.decode("utf-8"))
    if not isinstance(request,dict) or set(request)!={"pgn","max_cards"}:
        raise ValueError("P8_BAD_REQUEST")
    if type(request["max_cards"]) is not int or not 1<=request["max_cards"]<=MAX_CARDS:
        raise ValueError("P8_BAD_CARD_LIMIT")
    parse_pgn_text(request["pgn"])
    return request

def assistant_request(raw):
    """One position, optional standard-start history and explicitly chosen foil."""
    if not isinstance(raw,bytes) or len(raw)>MAX_POST_BYTES:raise ValueError("ASSISTANT_REQUEST_SIZE")
    req=json.loads(raw.decode("utf-8"))
    if not isinstance(req,dict) or "fen" not in req or set(req)-{"fen","history","manual","elo","nodes","question"}:raise ValueError("ASSISTANT_REQUEST_FIELDS")
    fen=req["fen"];history=req.get("history")
    if not isinstance(fen,str) or len(fen)>160:raise ValueError("ASSISTANT_FEN")
    if "history" in req and (not isinstance(history,list) or len(history)>400 or any(not isinstance(u,str) or len(u) not in (4,5) for u in history)):raise ValueError("ASSISTANT_HISTORY")
    b=board_from_history(fen,history)
    if not b.is_valid() or b.is_game_over(claim_draw=False):raise ValueError("ASSISTANT_BOARD")
    manual=req.get("manual")
    if manual is not None and (not isinstance(manual,str) or len(manual) not in (4,5) or chess.Move.from_uci(manual) not in b.legal_moves):raise ValueError("ASSISTANT_MANUAL")
    elo=req.get("elo",1800);nodes=req.get("nodes",40000);question=req.get("question","")
    if type(elo) is not int or elo not in (1200,1800,2400) or type(nodes) is not int or nodes not in (40000,120000):raise ValueError("ASSISTANT_SETTINGS")
    if not isinstance(question,str) or len(question)>600:raise ValueError("ASSISTANT_QUESTION")
    return {**req,"elo":elo,"nodes":nodes,"question":question},b
