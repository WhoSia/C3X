# R71-B1 — response to Claude audit and exact stratified recount
2026-12-03. Original R70 JSON SHA256 6b7093e217af95f68b2d47518d0371a04d5ba049217eb296a7b53d54329437e5, original ZIP CRC checked; local independent recount of all 24 prefixes and original R71 choices. Claude [audit](https://drive.google.com/file/d/1NILjVkDnm-v4as6xv3ypBPEDzTvQ2Jp5/view) accepted in substance. A certificate is a constructive local proof, not predictive performance. Geometry uses the outcome definition over all legal final actions, so capacity zero implies observed failure if all moves eligible. No information leakage from the chosen final engine action itself, but a structurally easy endpoint and a stronger information/cost regime.
| method | certified available (31) | no certificate (17) | total |
|---|---:|---:|---:|
| engine |30|14|44|
| joint geometry |31|16|47|
| joint hybrid |31|15|46|
| certificate-first |31|15|46|
| lexical |25|12|37|
| post-outcome oracle |31|17|48|
Certificate-first uses common two replies; maximize number of goals with all-eligible zero capacity then retain engine rank lexicographically, then UCI tuple. This differs from a per-goal two-reply selector; no hidden extra search budget. Engine selects a certificate in 23/31 but actually detects 30/31. Joint geometry gains two noncertified detections over engine and one over certificate-first; only remaining extra detection Rhd1 after d8a8 in exposed case1305a2ba02d0e4277df99841, central, 23 failing replies. No generalization; certificate-first shares enumeration overhead, not a cheap substitute for engine alone. R72 primary comparisons noncertified stratum and certificate-first. 
B2: Claude v9 tar SHA8315ceaf5a4f49ba6450a3462e375b6e0b2dc07e3be95ce0c47fe79a100f92a6 read. Archived self-play outputs 285/285 clock0 exact, 3/498 mismatch clock>0, D1 same score/full PV but different nodes. Code starts checking after full opening, not every book ply as docstring says; no binary digest in JSON. Accept finite empirical evidence, not universal equality for all profiles/search modes. Prefer history-preserving strategy/mirror implementation; no unconditional FEN-only unlock on this evidence.
B4 original frozen 4/8 FAIL preserved; Claude tactical subset 4/5, revised post-outcome 5/5 target is repair regression, not independent validation. No automatic merge of 25-commit v9. Need bounded equal-horizon late material witness with exact ply, not claim it causes preference. 
