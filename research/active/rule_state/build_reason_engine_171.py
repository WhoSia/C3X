"""Build Stockfish 17.1 with the move switch of build_castling_engine.py.

python build_reason_engine_171.py SOURCE NEW_DIRECTORY   (no download)
SOURCE is a clean sf_17.1 checkout with its two networks in src/. The patched
engine must search the same `bench` as the unpatched one when nothing is
forbidden; reply counts are probed by c3x_reason_check.capability.

C3X_BLOCK_MOVES and C3X_BLOCK_FROM mean the same as for SF16. C3X_BLOCK
(castling rights) and the capture switch x are not offered here.
Later versions keep their networks in Git LFS, which this project's cloud
sessions cannot reach; they need the network file from the user.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

COMMIT = "03e27488f3d21d8ff4dbf3065603afa21dbd0ef3"
EDITS = {
    "position.cpp": [("bool Position::legal(Move m) const {\n\n    assert(m.is_ok());\n", """int c3x_move_root = 1 << 30;
bool c3x_blocked_move(const Position& pos, Move m) {
    static const int first = std::getenv("C3X_BLOCK_FROM") ? std::atoi(std::getenv("C3X_BLOCK_FROM")) : 1;
    static char table[2][64][64];
    static const bool active = [] {
        const char* env = std::getenv("C3X_BLOCK_MOVES");
        std::string s = env ? env : "";
        bool any = false;
        for (size_t i = 0; i + 6 <= s.size(); i += 7)
            table[s[i] == 'b'][(s[i + 2] - 'a') + 8 * (s[i + 3] - '1')][(s[i + 4] - 'a') + 8 * (s[i + 5] - '1')] = s[i + 1], any = true;
        return any;
    }();
    if (!active || pos.game_ply() - c3x_move_root < first || pos.checkers()) return false;
    char c = table[pos.side_to_move()][m.from_sq()][m.to_sq()];
    return c && pos.piece_on(m.from_sq()) != NO_PIECE && " PNBRQK"[type_of(pos.piece_on(m.from_sq()))] == c;
}

bool Position::legal(Move m) const {

    assert(m.is_ok());
    if (c3x_blocked_move(*this, m)) return false;
"""), ("namespace Stockfish {", "#include <cstdlib>\n#include <string>\nnamespace Stockfish {")],
    "movegen.cpp": [("        if (((pinned & cur->from_sq()) || cur->from_sq() == ksq || cur->type_of() == EN_PASSANT)\n            && !pos.legal(*cur))\n",
                     "        if (c3x_blocked_move(pos, *cur) || (((pinned & cur->from_sq()) || cur->from_sq() == ksq || cur->type_of() == EN_PASSANT)\n            && !pos.legal(*cur)))\n"),
                    ("template<>\nExtMove* generate<LEGAL>", "bool c3x_blocked_move(const Position& pos, Move m);\ntemplate<>\nExtMove* generate<LEGAL>")],
    "search.cpp": [("void Search::Worker::start_searching() {\n", "extern int c3x_move_root;\nvoid Search::Worker::start_searching() {\n    if (is_mainthread()) c3x_move_root = rootPos.game_ply();\n"),
                   ("    threads.wait_for_search_finished();\n", "    threads.wait_for_search_finished();\n    c3x_move_root = 1 << 30;\n")],
    "perft.h": [("template<bool Root>\nuint64_t perft(Position& pos, Depth depth) {\n", "}\nnamespace Stockfish { extern int c3x_move_root; }\nnamespace Stockfish::Benchmark {\ntemplate<bool Root>\nuint64_t perft(Position& pos, Depth depth) {\n    if (Root) c3x_move_root = pos.game_ply();\n")],
}


def patch(text, edits, name):
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError(f"PATCH_SITE {name}: {text.count(old)}")
        text = text.replace(old, new)
    return text


def bench(exe):
    return int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(exe), "bench"], capture_output=True, text=True, cwd=Path(exe).parent).stderr).group(1))


def build(source, work):
    source, work = Path(source).resolve(), Path(work).resolve()
    if subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() != COMMIT:
        raise ValueError("SOURCE_COMMIT")
    out, counts = {}, {}
    for kind in ("stock", "patched"):
        shutil.copytree(source, work / kind, ignore=shutil.ignore_patterns(".git"))
        src = work / kind / "src"
        if kind == "patched":
            for name, edits in EDITS.items():
                path = src / name
                path.write_text(patch(path.read_text(encoding="utf-8"), edits, name), encoding="utf-8")
        log = subprocess.run(["make", "-j2", "build", "ARCH=x86-64-avx2"], cwd=src, capture_output=True, text=True)
        if log.returncode:
            raise RuntimeError(log.stderr[-3000:])
        out[kind], counts[kind] = src / "stockfish", bench(src / "stockfish")
    if counts["stock"] != counts["patched"]:
        raise ValueError(f"BENCH {counts}")
    return {**{k: str(v) for k, v in out.items()}, "bench": counts["stock"]}


if __name__ == "__main__":
    print(build(Path(sys.argv[1]), Path(sys.argv[2])))
