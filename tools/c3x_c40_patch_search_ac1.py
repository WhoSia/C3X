"""Research-only SF16 ordinary evaluation patch, restricted to exact FEN.

Never build into production binaries. Environment is immutable per process;
single-thread fixed-node offline study. No global activation replacement.
"""
import argparse
from pathlib import Path
from c3x_037_r81_patch_activation import replace

def patch(root):
    root=Path(root)
    a=root/"src/nnue/nnue_architecture.h";s=a.read_text()
    s=replace(s,"#include <memory>","#include <memory>\n#include <cstdlib>\n#include <iostream>")
    s=replace(s,"std::int32_t propagate(const TransformedFeatureType* transformedFeatures)",
        "std::int32_t propagate(const TransformedFeatureType* transformedFeatures, const int* c3x_expected = nullptr, const int* c3x_replacement = nullptr)")
    anchor="    fc_2.propagate(buffer.ac_1_out, buffer.fc_2_out);"
    s=replace(s,anchor,"""    if (c3x_expected) {
      if (!c3x_replacement) std::abort();
      for (int i = 0; i < FC_1_OUTPUTS; ++i)
        if (int(buffer.ac_1_out[i]) != c3x_expected[i]) std::abort();
      fc_2.propagate(buffer.ac_1_out, buffer.fc_2_out);
      const int original = buffer.fc_2_out[0];
      for (int i = 0; i < FC_1_OUTPUTS; ++i)
        buffer.ac_1_out[i] = static_cast<decltype(ac_1)::OutputType>(c3x_replacement[i]);
      fc_2.propagate(buffer.ac_1_out, buffer.fc_2_out);
      std::cerr << "C3X_HIT " << original << " " << buffer.fc_2_out[0] << std::endl;
    } else {
"""+anchor+"""
    }""")
    a.write_text(s)
    a=root/"src/nnue/evaluate_nnue.cpp";s=a.read_text()
    s=replace(s,"#include <fstream>","#include <fstream>\n#include <array>\n#include <cstdlib>")
    anchor="  // Evaluation function. Perform differential calculation."
    s=replace(s,anchor,"""  // Offline research hook. Disabled unless all three values are provided.
  struct C3XPatch {
    std::string fen;
    std::array<int, 32> expected{}, replacement{};
    C3XPatch() {
      const char* f = std::getenv("C3X_TARGET_FEN");
      const char* a = std::getenv("C3X_EXPECTED_AC1");
      const char* b = std::getenv("C3X_REPLACEMENT_AC1");
      if (!f && !a && !b) return;
      if (!f || !a || !b || !*f) std::abort();
      fen = f;
      auto read = [](const char* raw, auto& v) {
        std::istringstream in(raw);
        for (auto& x : v)
          if (!(in >> x) || x < 0 || x > 127) std::abort();
        std::string excess;
        if (in >> excess) std::abort();
      };
      read(a, expected);
      read(b, replacement);
    }
  };

"""+anchor)
    anchor="\n    const auto positional = network[bucket]->propagate(transformedFeatures);"
    s=replace(s,anchor,"""\n    static const C3XPatch patch;
    const bool hit = !patch.fen.empty() && pos.fen() == patch.fen;
    const auto positional = network[bucket]->propagate(transformedFeatures,
        hit ? patch.expected.data() : nullptr, hit ? patch.replacement.data() : nullptr);""")
    a.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");a=p.parse_args();patch(a.root)
