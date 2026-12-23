"""Build the Stockfish 16 used by the castling and reason checks (no download).

python build_castling_engine.py SOURCE NETWORK NEW_DIRECTORY
SOURCE is a clean sf_16 checkout, NETWORK nn-5af11540bbfe.nnue. Source commit,
network hash and bench are verified; the product modules probe the result.

Two switches, both silent when unset:
  C3X_BLOCK        castling rights whose move is never generated (KQkq)
  C3X_BLOCK_MOVES  moves that are illegal below the root, e.g. bPc7c5,wKe1h1:
                   colour, piece, from, to; castling as king takes rook. The
                   piece letter x stands for any piece, captures only. A
                   side in check may still play them, so a block cannot
                   create a mate. C3X_BLOCK_FROM=0 includes the root (tests).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]

MOVE_EDITS = {
    "position.cpp": [("bool Position::legal(Move m) const {\n\n  assert(is_ok(m));\n", """int c3x_move_root = 1 << 30;
bool c3x_blocked_move(const Position& pos, Move m) {
  static const int first = std::getenv("C3X_BLOCK_FROM") ? std::atoi(std::getenv("C3X_BLOCK_FROM")) : 1;
  static char table[2][64][64];
  static const bool active = [] {
    const char* env = std::getenv("C3X_BLOCK_MOVES");
    std::string s = env ? env : "";
    bool any = false;
    for (size_t i = 0; i + 6 <= s.size(); i += 7)
        table[s[i] == 'b'][(s[i+2] - 'a') + 8 * (s[i+3] - '1')][(s[i+4] - 'a') + 8 * (s[i+5] - '1')] = s[i+1], any = true;
    return any;
  }();
  if (!active || pos.game_ply() - c3x_move_root < first || pos.checkers()) return false;
  Color us = pos.side_to_move();
  char c = table[us][from_sq(m)][to_sq(m)];
  if (c == 'x') return pos.capture(m);
  return c && pos.piece_on(from_sq(m)) != NO_PIECE && " PNBRQK"[type_of(pos.piece_on(from_sq(m)))] == c;
}

bool Position::legal(Move m) const {

  assert(is_ok(m));
  if (c3x_blocked_move(*this, m)) return false;
""")],
    "movegen.cpp": [("""      if (  ((pinned & from_sq(*cur)) || from_sq(*cur) == ksq || type_of(*cur) == EN_PASSANT)
          && !pos.legal(*cur))
""", """      if (  c3x_blocked_move(pos, *cur)
          || (((pinned & from_sq(*cur)) || from_sq(*cur) == ksq || type_of(*cur) == EN_PASSANT)
          && !pos.legal(*cur)))
"""), ("template<>\nExtMove* generate<LEGAL>", "bool c3x_blocked_move(const Position& pos, Move m);\ntemplate<>\nExtMove* generate<LEGAL>")],
    "search.cpp": [("  if (Limits.perft)\n  {\n      nodes = perft<true>", "  c3x_move_root = rootPos.game_ply();\n\n  if (Limits.perft)\n  {\n      nodes = perft<true>"),
                   ('  sync_cout << "bestmove " <<', '  c3x_move_root = 1 << 30;\n  sync_cout << "bestmove " <<'),
                   ("/// MainThread::search() is started when", "extern int c3x_move_root;\n\n/// MainThread::search() is started when")],
}


def edits():
    from castling_mechanism import EDITS
    return {name: EDITS.get(name, []) + MOVE_EDITS.get(name, []) for name in {**EDITS, **MOVE_EDITS}}


if __name__ == "__main__":
    import capture_outer_native
    source, net, work = map(Path, sys.argv[1:4])
    work.mkdir(parents=True)
    print(capture_outer_native.build(source, net, work, edits(), ""))
