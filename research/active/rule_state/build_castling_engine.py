"""Build the Stockfish 16 that c3x_castling_claim needs (no download).

python build_castling_engine.py SOURCE NETWORK NEW_DIRECTORY
SOURCE is a clean sf_16 checkout, NETWORK nn-5af11540bbfe.nnue. Source commit,
network hash and bench are verified; the claim module probes the result again.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/inspector")]

if __name__ == "__main__":
    import capture_outer_native
    from castling_mechanism import EDITS
    source, net, work = map(Path, sys.argv[1:4])
    work.mkdir(parents=True)
    print(capture_outer_native.build(source, net, work, EDITS, ""))
