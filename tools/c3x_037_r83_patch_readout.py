"""R83B: isolated final-affine function probe, only in existing passive trace."""
import argparse
from pathlib import Path
from c3x_037_r81_patch_activation import patch as passive_patch, replace

def patch(root):
    passive_patch(root)
    p=Path(root)/"src/nnue/nnue_architecture.h"
    s=p.read_text()
    anchor='      emit("ac1", buffer.ac_1_out, FC_1_OUTPUTS);'
    probe='''      // Separate buffers: never alter live activations or the returned score.
      alignas(CacheLineSize) decltype(ac_1)::OutputBuffer basis{};
      alignas(CacheLineSize) decltype(fc_2)::OutputBuffer response{};
      fc_2.propagate(basis, response);
      const auto bias = response[0];
      std::cout << "C3X_READOUT " << FC_1_OUTPUTS + 1 << " " << bias;
      for (int i = 0; i < FC_1_OUTPUTS; ++i) {
        basis[i] = 1;
        fc_2.propagate(basis, response);
        std::cout << " " << int(response[0] - bias);
        basis[i] = 0;
      }
      std::cout << std::endl;'''
    p.write_text(replace(s,anchor,anchor+"\n"+probe))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");a=p.parse_args();patch(a.root)
