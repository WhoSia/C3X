"""Trace-only mixed0 intervention for pinned original SF16.

Use the passive R81 hook. Unlike ac1, this site has the native fc1 and
clipped activation downstream. Ordinary NNUE evaluation remains unchanged.
"""
import argparse
from pathlib import Path
from c3x_037_r81_patch_activation import patch as passive,replace

def patch(root):
    passive(root)
    path=Path(root)/"src/nnue/nnue_architecture.h"
    s=path.read_text()
    s=replace(s,"#include <iostream>","#include <iostream>\n#include <cstdlib>\n#include <sstream>")
    anchor="    fc_1.propagate(buffer.ac_sqr_0_out, buffer.fc_1_out);"
    code="""    // Explicit trace-only intervention after the two activation streams
    // have been concatenated, before the actual native fc1 and ac1.
    if (c3x_trace) {
      if (const char* supplied = std::getenv("C3X_C40_MIXED0")) {
        std::istringstream values(supplied);
        for (int i = 0; i < FC_0_OUTPUTS * 2; ++i) {
          int value;
          if (!(values >> value) || value < 0 || value > 127)
            std::abort();
          buffer.ac_sqr_0_out[i] = static_cast<decltype(ac_sqr_0)::OutputType>(value);
        }
        std::string excess;
        if (values >> excess) std::abort();
      }
    }
"""
    path.write_text(replace(s,anchor,code+anchor))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");a=p.parse_args();patch(a.root)
