"""How often can C3X say what a mistake runs into and how the better move stops it?

Preregistered 2026-12-24 (Claude) before any of these pairs is asked. Target:
Product. Sentence at stake: "Be2 runs into ...Kg6. After Bd3 the bishop guards
g6, so the king cannot get there." Today `story` recites two lines for a mistake
without a single refutation, and both often end in "level".

Pairs: the played mistakes of right_idea.py (British tournaments, loss 50 to 300
cp), in order of game hash, the first 160. Their positions and losses are known,
nothing about reasons. product/c3x_better_move.py, SF16 with forbidden moves.
Development positions of the module (five, and the mistakes of the Evergreen
Game) are not among them. Changed before any run: a reply that takes something
after the mistake and nothing after the better move counts as stopped.

Per separated pair:
  FIRST  the engine's best reply to the mistake explains the gap (as before);
  ANY    one of the tested replies does (up to four best replies to the mistake,
         and the best replies to the other good moves);
  SHOWN  ANY, and for one of them the board shows how the better move stops it
         in a way the mistake does not;
  FAKE   control: as many other legal replies as were tested, by hash, none of them
         tested: does one of them explain the gap?
Second engine: SF17.1 with the same forbidden move, where it prefers the same move
beyond its noise: is the told reply a reason there too?

Rules:
  TRUST: upper Wilson end of FAKE < .15 and lower Wilson end of the 17.1 share >= .60
    (at least 30 asked). NOT_TRUSTED: lower end of FAKE > .15 or upper end of
    the share < .60. Else UNCLEAR.
  USEFUL: lower Wilson end of SHOWN >= .20. MARGINAL: upper end < .10. Else SOME.
Fewer than 60 separated pairs: HOLD.
Use fixed in advance: with TRUST and not MARGINAL `why` and `story` say both
halves where SHOWN, the first half where ANY; everything else stays silent.
Reported: ANY minus FIRST; which mechanisms; the texts of the first ten pairs as
they come out, good or bad.
Gates (else HOLD): bench of both engines, capability of both, three pairs repeated.
Scope: finite searches; the board fact and the reason are separate facts, and
that a move is stopped does not prove that it was the reason (PREVENTED_REPLY).
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "product")]
import c3x_better_move as B
import c3x_reason_check as R

SEED, PAIRS = "C3X-better-move-20261224", 160


def pick(rows, n=PAIRS):
    return [{"game": r["game"], "fen": r["fen"], "better": r["a"], "worse": r["b"]} for r in sorted(rows, key=lambda r: r["game"])[:n]]


def fakes(fen, worse, tested, n):
    """n untested legal replies to the worse move, by hash."""
    at = chess.Board(fen)
    at.push_uci(worse)
    used, out = {c for codes in tested for c in codes}, {}
    for m in sorted(at.legal_moves, key=lambda m: hashlib.sha256(f"{SEED}|{fen}|{m.uci()}".encode()).hexdigest()):
        codes = tuple(R.option_moves(at, m))
        if not used & set(codes):
            used |= set(codes)
            out[codes] = (m, "FAKE")
        if len(out) == n:
            break
    return out


def ask(make, pair):
    board = chess.Board(pair["fen"])
    a, b = (chess.Move.from_uci(pair[k]) for k in ("better", "worse"))
    with make() as (engine, _):
        gaps, bands, lines = R.measure(engine, pair["fen"], [a.uci(), b.uci()], R.DEPTHS)
        report = {"gap_cp": gaps, "bands_cp": bands, "lines": lines}
        if R.judge(gaps, gaps, bands)["status"] in ("HOLD_INCOMPLETE", "NOT_SEPARATED"):
            return {**pair, "status": R.judge(gaps, gaps, bands)["status"], "gap_cp": gaps, "bands_cp": bands}
        options = B.wanted(engine, board, a, b)
    card = B.explain(make, pair["fen"], a.uci(), b.uci(), report, candidates=options)
    first = next(iter(options), None)
    fake = B.explain(make, pair["fen"], a.uci(), b.uci(), report, candidates=fakes(pair["fen"], b.uci(), options, len(options)))
    return {**pair, "status": "SEPARATED", "card": card, "text": B.words(card), "ANY": card["status"] == "EXPLAINED",
            "FIRST": any(tuple(r["codes"]) == first for r in card.get("reasons", [])), "SHOWN": bool(card.get("reason", {}).get("how")),
            "FAKE": fake["status"] == "EXPLAINED", "fake": fake.get("reasons", [])}


def transfer(make, row):
    """The told reply asked of the second engine."""
    pair = [row["better"], row["worse"]]
    with make() as (engine, _):
        gaps, bands, _ = R.measure(engine, row["fen"], pair, R.DEPTHS)
    if R.judge(gaps, gaps, bands)["status"] in ("HOLD_INCOMPLETE", "NOT_SEPARATED"):
        return {"status": "NOT_ASKED", "gap_cp": gaps}
    blocked = R.blocked_gaps(make, row["fen"], pair, row["card"]["reason"]["codes"], R.DEPTHS)
    return {"status": R.judge(gaps, blocked, bands)["status"], "gap_cp": gaps, "blocked_cp": blocked}


def wilson(k, n, z=1.959964):
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    m, w = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** .5
    return [(m - w) / d, (m + w) / d]


def summary(rows):
    real = [r for r in rows if r["status"] == "SEPARATED"]
    n = len(real)
    out = {"pairs": len(rows), "separated": n, **{k: sum(r[k] for r in real) for k in ("FIRST", "ANY", "SHOWN", "FAKE")}}
    out["shares"] = {k: [out[k] / n if n else None, *wilson(out[k], n)] for k in ("FIRST", "ANY", "SHOWN", "FAKE")}
    asked = [r["second"]["status"] for r in real if "second" in r and r["second"]["status"] != "NOT_ASKED"]
    k, m = asked.count("EXPLAINS"), len(asked)
    out["second"] = {"asked": m, "also": k, "wilson": wilson(k, m)}
    fake, also, shown = wilson(out["FAKE"], n), wilson(k, m), wilson(out["SHOWN"], n)
    if n < 60:
        return {**out, "trust": "HOLD", "use": "HOLD"}
    out["trust"] = "NOT_TRUSTED" if fake[0] > .15 or m >= 30 and also[1] < .60 else "TRUST" if fake[1] < .15 and m >= 30 and also[0] >= .60 else "UNCLEAR"
    out["use"] = "USEFUL" if shown[0] >= .20 else "MARGINAL" if shown[1] < .10 else "SOME"
    return out


def bench(path):
    text = subprocess.run([str(path), "bench"], capture_output=True, text=True).stderr
    return int(re.search(r"Nodes searched\s*:\s*(\d+)", text).group(1))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mistakes", type=Path, help="result file of right_idea.py")
    p.add_argument("--engine", type=Path, default=os.environ.get("C3X_CASTLING_ENGINE"))
    p.add_argument("--second", type=Path, required=True, help="patched Stockfish 17.1")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    start, profile = time.time(), evaluation_profile("engine-default", threads=1, hash_mib=64)
    first, other = R.sessions(a.engine, profile), R.sessions(a.second, profile)
    gates = {"bench16": bench(a.engine) == 2593605, "bench171": bench(a.second) == 2030154, "can_forbid": R.capability(a.engine)["pass"] and R.capability(a.second)["pass"]}
    raw = a.mistakes.read_bytes()
    work, rows = pick(json.loads(raw)["rows"]), []
    with ThreadPoolExecutor(2) as pool:
        for r in pool.map(lambda x: ask(first, x), work):
            rows.append(r)
            if len(rows) % 20 == 0:
                print(len(rows), round((time.time() - start) / 60, 1), {k: v for k, v in summary(rows).items() if k in ("separated", "FIRST", "ANY", "SHOWN", "FAKE")}, flush=True)
        told = [r for r in rows if r.get("ANY")]
        for r, s in zip(told, pool.map(lambda r: transfer(other, r), told)):
            r["second"] = s
        clean = lambda x: json.dumps({k: v for k, v in x.items() if k != "second"}, sort_keys=True)
        gates["repeat"] = all(clean(ask(first, w)) == clean(r) for w, r in list(zip(work, rows))[:3])
    main_ = summary(rows)
    if not all(gates.values()):
        main_["trust"] = main_["use"] = "HOLD"
    kinds = {}
    for r in rows:
        if r.get("SHOWN"):
            k = r["card"]["reason"]["how"]["kind"]
            kinds[k] = kinds.get(k, 0) + 1
    out = {"schema": "c3x-better-move-survey-v1", "mistakes_sha256": hashlib.sha256(raw).hexdigest(), "gates": gates, "minutes": (time.time() - start) / 60, "main": main_, "kinds": kinds, "rows": rows}
    a.out.write_text(json.dumps(out))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
