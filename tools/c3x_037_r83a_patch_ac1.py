"""R83A trace-only ac1 replacement. No effect in ordinary search."""
import argparse
from pathlib import Path
from c3x_037_r81_patch_activation import patch as passive,replace

def patch(root):
    passive(root)
    path=Path(root)/"src/nnue/nnue_architecture.h"
    s=path.read_text()
    s=replace(s,"#include <iostream>","#include <iostream>\n#include <cstdlib>\n#include <sstream>\n#include <stdexcept>")
    anchor="    fc_2.propagate(buffer.ac_1_out, buffer.fc_2_out);"
    code="""    // Only the explicit correct-bucket diagnostic call can change this buffer.
    if (c3x_trace) {
      if (const char* supplied = std::getenv("C3X_R83_AC1")) {
        std::istringstream values(supplied);
        for (int i = 0; i < FC_1_OUTPUTS; ++i) {
          int value;
          if (!(values >> value) || value < 0 || value > 127)
            throw std::runtime_error("C3X_R83_AC1 malformed");
          buffer.ac_1_out[i] = static_cast<decltype(ac_1)::OutputType>(value);
        }
        std::string excess;
        if (values >> excess) throw std::runtime_error("C3X_R83_AC1 extra");
      }
    }
"""
    path.write_text(replace(s,anchor,code+anchor))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");a=p.parse_args();patch(a.root)
