#!/usr/bin/env python3
"""R60: compose exact R59 overlay; retry-only scalar exchange."""
import argparse,hashlib,json,sys
from pathlib import Path
from c3x_032_r59_retry_contact_overlay import main as r59_main
ANCHOR='    std::ofstream snap((r59_retry?"r59_snapshot.bin":"r41_snapshot.bin"),std::ios::binary|std::ios::trunc);'
HELPER=r'''
    if (r59_retry) {
        const char* receiver=std::getenv("C3X_R60_RECEIVER");
        const char* image=std::getenv("C3X_R60_IMAGE");
        if (receiver || image) {
            if (!receiver || !image) std::abort();
            std::ifstream in(receiver,std::ios::binary), other(image,std::ios::binary);
            if (!in || !other) std::abort();
            std::vector<char> desired[4];
            size_t changed=0;
            for (int k=0;k<4;++k) {
                const auto& r=r41_ranges[k];
                std::vector<char> expected(r.size);
                desired[k].resize(r.size);
                if (!in.read(expected.data(),r.size) || !other.read(desired[k].data(),r.size)
                    || std::memcmp(expected.data(),r.base,r.size)!=0) std::abort();
                for (size_t off=0;off<r.size;off+=r.width) {
                    if (std::memcmp(expected.data()+off,desired[k].data()+off,r.width)!=0) {
                        if (k!=0 || off!=324*r.width) std::abort();
                        ++changed;
                    }
                }
            }
            if (in.peek()!=std::char_traits<char>::eof() || other.peek()!=std::char_traits<char>::eof()) std::abort();
            const auto& r=r41_ranges[0];
            std::memcpy(const_cast<char*>(r.base)+324*r.width,desired[0].data()+324*r.width,r.width);
            std::cerr << "C3X_R60_SPLICE changed=" << changed << '\n';
        }
    }
'''
def main():
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("manifest",type=Path);a=p.parse_args()
    parent=a.manifest.with_name("R59_PARENT_MANIFEST.json")
    sys.argv=[sys.argv[0],str(a.source),str(parent)];r59_main()
    path=a.source/"src/search.cpp";old=path.read_bytes().decode()
    if old.count(ANCHOR)!=1:raise ValueError("R60 anchor")
    new=old.replace(ANCHOR,HELPER+ANCHOR,1)
    if new.replace(HELPER,"",1)!=old:raise ValueError("R60 reverse")
    path.write_bytes(new.encode())
    h=lambda s:hashlib.sha256(s.encode()).hexdigest()
    a.manifest.write_text(json.dumps({"parent":json.loads(parent.read_text()),"search_before":h(old),"search_after":h(new),"roundtrip":True,"scope":"attempt28 only mainHistory[324]; exact full-image validation"},sort_keys=True)+"\n")
if __name__=="__main__":main()
