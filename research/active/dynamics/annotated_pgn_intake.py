"""Offline inventory of annotated PGNs; no engine, human labels or text export.

The source owner supplies the file and its provenance. A parsed variation is
not a human reason. Counts are candidates for independent source review.
"""
import argparse
import hashlib
import io
import json
import re
from pathlib import Path

import chess.pgn

DIRECTIVE = re.compile(r"\[%[^\]]*\]")
NAG_TEXT = re.compile(r"^[!?+\-=\s]+$")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def note_kind(comment):
    remainder = DIRECTIVE.sub("", comment).strip()
    if not remainder or NAG_TEXT.fullmatch(remainder):
        return "directive_or_symbol" if comment.strip() else None
    return "text_candidate"


def inventory(raw, source_id, encoding="utf-8-sig"):
    # Do not silently substitute replacement characters or mistake HTML for PGN.
    data = raw.decode(encoding)
    if not data.lstrip().startswith("["):
        raise ValueError("expected a header-bearing PGN")
    stream = io.StringIO(data)
    games, seen = [], set()
    while (game := chess.pgn.read_game(stream)) is not None:
        if game.errors or not game.variations:
            games.append({"status": "QUARANTINE", "ordinal": len(games) + 1,
                          "parse_errors": len(game.errors)})
            continue
        main = [move.uci() for move in game.mainline_moves()]
        start = game.board().fen(en_passant="fen")
        game_id = digest(json.dumps([start, main], separators=(",", ":")))
        row = {"status": "DUPLICATE" if game_id in seen else "PARSED",
               "ordinal": len(games) + 1, "game_id": game_id,
               "initial_fen": start, "mainline_uci": main,
               "notes": [], "branches": [], "nag_nodes": 0}
        seen.add(game_id)
        # path is a full UCI history from the declared starting board.
        stack = [(game, [], game.board(), True)]
        while stack:
            node, path, board, on_mainline = stack.pop()
            if node.nags:
                row["nag_nodes"] += 1
            for field in ("starting_comment", "comment"):
                comment = getattr(node, field, "")
                kind = note_kind(comment)
                if kind is not None:
                    row["notes"].append({"path": path, "field": field,
                                         "on_mainline": on_mainline,
                                         "anchor_path": path[:-1] if field == "starting_comment" else path,
                                         "kind": kind, "text_sha256": digest(comment)})
            for i, child in reversed(list(enumerate(node.variations))):
                uci = child.move.uci()
                if i:
                    row["branches"].append({"origin_path": path,
                                            "origin_fen": board.fen(en_passant="fen"),
                                            "alternative_uci": uci,
                                            "mainline_sibling_uci": node.variations[0].move.uci()
                                            if on_mainline else None})
                next_board = board.copy(stack=False)
                next_board.push(child.move)
                stack.append((child, path + [uci], next_board, on_mainline and i == 0))
        games.append(row)
    parsed = [g for g in games if g["status"] in ("PARSED", "DUPLICATE")]
    texts = {g["game_id"] for g in parsed if any(n["kind"] == "text_candidate" for n in g["notes"])}
    branches = {g["game_id"] for g in parsed if g["branches"]}
    return {"source_id": source_id, "encoding": encoding, "source_sha256": hashlib.sha256(raw).hexdigest(),
            "status": "HOLD_SOURCE_REVIEW" if parsed else "HOLD_NO_VALID_GAMES",
            "counts": {"records": len(games), "unique_valid": len(seen),
                       "quarantined": sum(g["status"] == "QUARANTINE" for g in games),
                       "duplicate": sum(g["status"] == "DUPLICATE" for g in games),
                       "with_variations": len(branches),
                       "with_text_candidates": len(texts),
                       "with_both": len(branches & texts)},
            "games": games}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgn", type=Path)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.pgn.read_bytes(), args.source_id, args.encoding)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result["counts"]))


if __name__ == "__main__":
    main()
