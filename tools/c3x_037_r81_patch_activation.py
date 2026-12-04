"""Exact upstream SF16 passive trace-only NNUE activation instrumentation.
The original forward calculations are unchanged; only trace_evaluate's correct
bucket asks propagate() to print its buffers. No copied third-party implementation.
"""
import argparse
from pathlib import Path
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError("R81 source anchor: "+a[:100])
    return s.replace(a,b)
def patch(root):
    root=Path(root)
    a=root/"src/nnue/nnue_architecture.h";s=a.read_text()
    s=replace(s,"#include <memory>","#include <memory>\n#include <iostream>")
    s=replace(s,"std::int32_t propagate(const TransformedFeatureType* transformedFeatures)","std::int32_t propagate(const TransformedFeatureType* transformedFeatures, bool c3x_trace = false)")
    s=replace(s,"    return outputValue;",'''    if (c3x_trace) {
      auto emit = [](const char* name, const auto* data, int n) {
        std::cout << "C3X_ACT " << name << " " << n;
        for (int i = 0; i < n; ++i) std::cout << " " << int(data[i]);
        std::cout << std::endl;
      };
      emit("fc0", buffer.fc_0_out, FC_0_OUTPUTS + 1);
      emit("mixed0", buffer.ac_sqr_0_out, FC_0_OUTPUTS * 2);
      emit("fc1", buffer.fc_1_out, FC_1_OUTPUTS);
      emit("ac1", buffer.ac_1_out, FC_1_OUTPUTS);
      std::cout << "C3X_ACT scalar 3 " << buffer.fc_2_out[0] << " " << fwdOut << " " << outputValue << std::endl;
    }
    return outputValue;''')
    a.write_text(s)
    a=root/"src/nnue/evaluate_nnue.cpp";s=a.read_text()
    s=replace(s,"      const auto positional = network[bucket]->propagate(transformedFeatures);",'''      const bool c3x_trace = (bucket == t.correctBucket);
      if (c3x_trace) {
        std::cout << "C3X_ACT meta 3 " << bucket << " " << materialist << " " << int(pos.side_to_move()) << std::endl;
        std::cout << "C3X_ACT transform " << TransformedFeatureDimensions;
        for (IndexType i = 0; i < TransformedFeatureDimensions; ++i)
          std::cout << " " << int(transformedFeatures[i]);
        std::cout << std::endl;
      }
      const auto positional = network[bucket]->propagate(transformedFeatures, c3x_trace);''')
    a.write_text(s)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");a=p.parse_args();patch(a.root)
