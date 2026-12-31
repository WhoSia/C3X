"""Synthetic concept coverage audit, not a chess-strength or truth benchmark.

Only position/move facts are measured. Expected concepts are declared before
measurement; missing categories and missing/negative evidence stay UNCOVERED.
No engine search, source mixing, or inferred master frequency.

The official per-phase counts are unchanged by the hangs quality gate: a row
records `blunder_hangs` (one-ply board fact: the moved piece can be taken next
ply for at least HANG_DROP_CP material), a COVERED cell on such a move carries
the separate warning `COVERED_BUT_HANGS`, and the top-level `quality_gated`
view recounts with those cells as GATED.
"""
import json
from collections import Counter

import chess
import c3x_commentary_taxonomy as taxonomy
import c3x_phase_concepts as concepts
import c3x_polywdl_bridge as bridge
from c3x_concept_contrast import material_balance_cp, own_passed_pawns, pawn_islands

# (id, phase, legal source position, SAN sequence through chosen move, demands)
CASES = (
    ("O1", "opening", chess.STARTING_FEN, "e4", ("center_control",)),
    ("O2", "opening", chess.STARTING_FEN, "d4 d5 Nf3", ("development", "center_control")),
    ("O3", "opening", chess.STARTING_FEN, "e4 e5 Nf3 Nc6 Bc4 Nf6 O-O",
     ("king_safety", "book_exit_transition")),
    ("M1", "middlegame", "2r3k1/pp3ppp/4p3/3pP3/3P4/2R2N2/PP3PPP/6K1 w - - 0 1",
     "Rc7", ("piece_activity", "multi_move_plan", "weakness_exploitation")),
    ("M2", "middlegame", "6k1/pp3ppp/4p3/3p4/3P4/4PN2/PP3PPP/6K1 w - - 0 1",
     "e4", ("pawn_structure", "pawn_break_plan")),
    ("M3", "middlegame", "3r2k1/pp3ppp/4p3/8/8/2N5/PP3PPP/3R2K1 w - - 0 1",
     "h3", ("prophylaxis", "king_safety", "weakness_exploitation")),
    ("T1", "tactics", "4k3/8/8/3q4/8/2N5/8/4K3 w - - 0 1",
     "Nxd5", ("material", "tactical_motif", "refutation")),
    ("T2", "tactics", "6k1/4Q3/5K2/8/8/8/8/8 w - - 0 1",
     "Qg7#", ("king_safety", "tactical_motif", "necessity")),
    ("T3", "tactics", "4k3/8/3q4/8/8/2N5/8/4K3 w - - 0 1",
     "Nb5", ("tactical_motif", "refutation")),
    ("E1", "endgame", "8/8/4k3/8/4K3/4P3/8/8 w - - 0 1",
     "Kd4", ("opposition", "prophylaxis")),
    ("E2", "endgame", "7k/P7/8/8/8/8/8/4K3 w - - 0 1",
     "a8=Q+", ("material", "pawn_structure", "promotion_race")),
    ("E3", "endgame", "6k1/8/4p3/8/3P4/8/4K3/8 w - - 0 1",
     "d5", ("pawn_structure", "king_activity", "promotion_race")),
)

def _play(fen, sequence):
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("INVALID_SYNTHETIC_POSITION")
    tokens = sequence.split()
    for san in tokens[:-1]:
        board.push_san(san)
    move = board.parse_san(tokens[-1])
    return board, move

def _facts(board, move):
    after = board.copy()
    mover = board.turn
    after.push(move)
    attacks = after.attacks(move.to_square) - after.pieces(chess.KING, mover)
    own = after.occupied_co[mover]
    enemy = after.occupied_co[not mover]
    before_moves = board.attacks(move.from_square) - chess.SquareSet(board.occupied_co[mover])
    after_moves = attacks - chess.SquareSet(own)
    motifs = []
    if after.is_checkmate():
        motifs.append("mate")
    if board.is_capture(move):
        motifs.append("capture")
    if len(attacks & chess.SquareSet(enemy)) >= 2:
        motifs.append("multiple_attacked_targets")
    if any(after.is_pinned(not mover, sq) and not board.is_pinned(not mover, sq)
           for sq in chess.SQUARES if after.color_at(sq) == (not mover)):
        motifs.append("new_absolute_pin")
    structures = []
    if own_passed_pawns(board, mover) != own_passed_pawns(after, mover):
        structures.append("passed_pawn_set_changed")
    if pawn_islands(board, mover) != pawn_islands(after, mover):
        structures.append("pawn_island_count_changed")
    home = {chess.B1, chess.G1, chess.C1, chess.F1} if mover else {chess.B8, chess.G8, chess.C8, chess.F8}
    activity = ["moved_piece_attack_mobility_increased"] if len(after_moves) > len(before_moves) else []
    if board.piece_type_at(move.from_square) == chess.ROOK and chess.square_rank(move.to_square) == (6 if mover else 1):
        activity.append("rook_reaches_seventh_rank")
    facts = {
        "material_delta_cp": material_balance_cp(after, mover) - material_balance_cp(board, mover),
        "king_in_check": after.is_check(),
        "develops": move.from_square in home and board.piece_type_at(move.from_square) in (chess.KNIGHT, chess.BISHOP),
        "center_squares_attacked": [chess.square_name(sq) for sq in (chess.D4, chess.E4, chess.D5, chess.E5)
                                    if sq in attacks or sq == move.to_square],
        "pawn_structure_facts": structures,
        "piece_activity_facts": activity,
        "tactical_motifs": motifs,
    }
    # No prophylaxis or strategic necessity from one-ply geometry.
    return after, facts

HANG_DROP_CP = 300  # same threshold as the claim guard's blunder_cp


def hang_facts(board, move):
    """One-ply board fact: can the moved piece be captured next ply for >=300 cp?

    After the move, try every legal opponent capture of the moved piece, then
the mover's best immediate recapture on that square.  The worst resulting
material change (mover's view) is reported.  No engine and no deeper line.
    """
    mover = board.turn
    after = board.copy()
    after.push(move)
    base = material_balance_cp(board, mover)
    worst, capture_san = 0, None
    for reply in after.legal_moves:
        if reply.to_square != move.to_square or not after.is_capture(reply):
            continue
        taken = after.copy()
        taken.push(reply)
        outcome = material_balance_cp(taken, mover)
        for recapture in taken.legal_moves:
            if recapture.to_square == move.to_square and taken.is_capture(recapture):
                back = taken.copy()
                back.push(recapture)
                outcome = max(outcome, material_balance_cp(back, mover))
        drop = outcome - base
        if drop < worst:
            worst, capture_san = drop, after.san(reply)
    return {"blunder_hangs": worst <= -HANG_DROP_CP, "hang_drop_cp": worst,
            "hang_capture": capture_san}


def _book_fixture(board, move):
    """One in-memory invented frequency entry; contains no actual master data."""
    raw = (move.from_square << 6) | move.to_square
    return bridge.RECORD_STRUCT.pack(int(bridge.polyglot_key(board.fen()), 16), raw, 1, 0)

def coverage():
    rows = []
    for case_id, phase, fen, san, demands in CASES:
        board, move = _play(fen, san)
        after, facts = _facts(board, move)
        facts.update(concepts.facts(board, move))
        # Out-of-book means absent from this *synthetic* book only.
        book = _book_fixture(board, move) if case_id == "O3" else None
        context = bridge.build_context(after.fen(), book=book)
        if book is not None and not context["rejected"]:
            facts["in_book_after"] = context["book"]["in_book"]
        results = {}
        for concept in demands:
            if concept not in taxonomy.TAXONOMY and concept not in concepts.NEEDS:
                results[concept] = {"status": "UNCOVERED", "reason": "NO_TAXONOMY_CATEGORY"}
            else:
                verdict = (concepts.classify if concept in concepts.NEEDS else taxonomy.classify_agreement)(concept, facts)
                results[concept] = {"status": "COVERED" if verdict["status"] == "agree" else "UNCOVERED",
                                    "reason": verdict["reason"], "taxonomy_status": verdict["status"]}
        hang = hang_facts(board, move)
        if hang["blunder_hangs"]:
            for verdict in results.values():
                if verdict["status"] == "COVERED":
                    verdict["warning"] = "COVERED_BUT_HANGS"
        rows.append({"id": case_id, "phase": phase, "fen": board.fen(), "move": move.uci(),
                     "demands": results, "source_track": bridge.BOOK_TRACK if book is not None else None,
                     "bridge_status": context["evidence_status"], "eval": context["eval"],
                     "blunder_hangs": hang["blunder_hangs"], "hang_drop_cp": hang["hang_drop_cp"],
                     "hang_capture": hang["hang_capture"]})
    per_phase = {}
    for row in rows:
        per_phase.setdefault(row["phase"], Counter()).update(v["status"] for v in row["demands"].values())
    by_concept = {}
    for row in rows:
        for concept, verdict in row["demands"].items():
            by_concept.setdefault(concept, Counter()).update([verdict["status"]])
    return {"schema": "c3x-idea-coverage-v1", "synthetic": True,
            "scope": "declared demand vs taxonomy/fact availability, not explanatory correctness",
            "rows": rows, "per_phase": per_phase, "by_concept": by_concept,
            "quality_gated": quality_gated(rows),
            "tracks": {track: sum(row["source_track"] == track for row in rows) for track in bridge.TRACKS}}


def quality_gated(rows):
    """Separate view: COVERED cells on a blunder-hangs move count as GATED.

    The official `coverage()` counts are not changed; this view only re-counts.
    """
    per_phase, by_concept, excluded = {}, {}, []
    for row in rows:
        statuses = {}
        for concept, verdict in row["demands"].items():
            status = verdict["status"]
            if status == "COVERED" and verdict.get("warning") == "COVERED_BUT_HANGS":
                status = "GATED"
                excluded.append({"id": row["id"], "concept": concept,
                                 "warning": "COVERED_BUT_HANGS",
                                 "hang_capture": row["hang_capture"],
                                 "hang_drop_cp": row["hang_drop_cp"]})
            statuses[concept] = status
            by_concept.setdefault(concept, Counter()).update([status])
        per_phase.setdefault(row["phase"], Counter()).update(statuses.values())
    return {"rule": "COVERED cells on a move whose moved piece can be captured next ply "
                    "for at least %d cp are GATED (COVERED_BUT_HANGS); official counts unchanged" % HANG_DROP_CP,
            "per_phase": per_phase, "by_concept": by_concept, "excluded": excluded}

if __name__ == "__main__":
    print(json.dumps(coverage(), indent=2, sort_keys=True))
