"""Research-only scalar mediator control for pinned SF16, normal evaluation only.

The original positional scalar already contains the fc2 readout and skip.
Match the signed RAW delta before complexity and output scaling.
No channel edit, no change to the passive trace_evaluate network path.
"""
import argparse
from pathlib import Path
from c3x_037_r81_patch_activation import replace

def patch(root):
    p=Path(root)/"src/nnue/evaluate_nnue.cpp"
    s=p.read_text()
    s=replace(s,"#include <fstream>","#include <fstream>\n#include <cstdlib>")
    anchor="\n    const auto positional = network[bucket]->propagate(transformedFeatures);"
    s=replace(s,anchor,"""
    struct ScalarControl {
      std::string fen;
      int delta = 0;
      ScalarControl() {
        const char* f = std::getenv("C3X_TARGET_FEN");
        const char* d = std::getenv("C3X_SCALAR_DELTA");
        if (!f && !d) return;
        if (!f || !*f || !d) std::abort();
        fen = f;
        std::istringstream in(d);
        std::string excess;
        if (!(in >> delta) || delta < -100000 || delta > 100000 || (in >> excess))
          std::abort();
      }
    };
    static const ScalarControl control;
    auto positional = network[bucket]->propagate(transformedFeatures);
    if (!control.fen.empty() && pos.fen() == control.fen) {
      const auto original = positional;
      positional += control.delta;
      std::cerr << "C3X_HIT " << original << " " << positional << std::endl;
    }""")
    p.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");patch(p.parse_args().root)
