"""Is forbidding a move better than looking at the engine's two best moves?

Preregistered 2026-12-24 (Claude) before any search on these positions. Paper
mainline, open question of Stage 1 (PAPER_MAINLINE_SKETCH_20261224); targets
Search and planning, and Product. Learner sentence at stake: "A is better
because of ...Nb6". It is not in doubt itself; in doubt is whether saying it
needs a modified engine, or only the two lines any engine prints.

The attack: when the opponent's best reply is forbidden he plays the second
best. So the test may only say "the second reply is much worse". The random
moves used as controls so far do not answer this: they are bad moves.

Rules compared, for two options of a separated pair (A better, B worse): the
REPLY to B and the FOLLOW_UP of A, as proposed by the product.
  BAN   the product: the move is forbidden below the root, gap searched again.
  TWO   no ban. In the position where the move is played, one search with
        MultiPV 2, at depth d-1 for the reply, d-2 for the follow-up. Cost =
        best score minus best score without the move, for the side that plays
        it; 0 if another move is best. The gap left is gap minus cost, judged
        by the product's own judge(): half at every depth 12-15, beyond noise.
  NAME  always say it, without a test.
  AGAIN the ban with the halfmove clock raised by one: how far the ban agrees
        with itself under a change that means nothing.
A missing, bounded, mate or unequal-depth score counts as "not named" for all.

ENDINGS (truth known): kpk_reasons.py numbers 321 to 440 per side, never
searched; pairs separated in the right direction. Two truths, because the first
favours BAN by construction and the second favours TWO:
  WHOLE the move is forbidden for the whole line (kpk_truth.explains)
  ONCE  it is missing only in the position where the line plays it
Per truth: D = accuracy of BAN minus accuracy of TWO over options, pair
bootstrap, 95%. TWO_ENOUGH: high end of D < .05. Else BAN_BETTER: low end > 0.
Else UNCLEAR. Fewer than 80 pairs: HOLD. Precision and recall of all rules
reported.

GAMES (no truth): rozim/ChessData aaadf90e, Chessopolis.com CANADA and CROATIA,
read by no earlier study; positions, groups and windows as in why_strong.py,
new seed. Batches of 40 + 40; stop after a batch with >= 240 separated pairs, 10
batches or 45 minutes; the stop looks at nothing below. Overlap J(X) = options
named by BAN and X / options named by BAN or X. L = J(AGAIN) - J(TWO), pair
bootstrap, 95%. SAME: high end of L < .10. DIFFERENT: low end > .10. Else
UNCLEAR. Fewer than 150 separated pairs or 80 options named by BAN: HOLD.
Reported without a rule: share of pairs with a named move under each rule, the
two kinds and groups apart, counts of BAN only and TWO only.

Gates (failure -> HOLD): bench 2,593,605 and capability probe; the first five
separated pairs repeated identically; TWO gives the same numbers on an unmodified
Stockfish 16 for them; random moves at the same places are named by TWO in at
most .05.

Use fixed in advance:
  TWO_ENOUGH for both truths and SAME: the paper recommends two lines for early
    reasons and may not say that a ban is needed for them; `why` on an
    unmodified engine becomes the next product step.
  BAN_BETTER for both truths: the paper may say that the ban is needed.
  Anything else: the paper shows both rules and claims neither as better.
Nothing in the product changes in this unit.
Scope: SF16, no history. ENDINGS is one ending in which the engine knows the
result, so it tests the logic of the rules, not their judgement. J has no truth.
A run of the pipeline on six exposed pairs of why_strong.py came first; it is in no
count.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.engine

import reason_coverage as C
import c3x_reason_check as R
import castling_claim_fresh as F
import fresh_silences as Q

SEED, BATCH, WANT, BATCHES, MINUTES = "C3X-two-lines-20261224", 40, 240, 10, 45
FILES = {"CANADA.pgn": "a2bf370fe11cd789639bac7638fd078b8cc99851f3ff07bb55bd2d8c686019d5", "CROATIA.pgn": "dfa43bdbb0d15153007667cbe10dfb7d9a141b5c5861fd43e1ac8d96ecef1a6e"}
OPTIONS, RULES, MARGIN = {"REPLY": 1, "FOLLOW_UP": 2}, ("BAN", "TWO", "NAME", "AGAIN"), .10
NONE = {"status": "NO", "blocked_cp": None}


def games(folder):
    import chess.pgn
    out = {}
    for name, sha in FILES.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"SHA {name}")
        with (folder / name).open(encoding="latin-1") as f:
            while (g := chess.pgn.read_game(f)) is not None:
                moves = [m.uci() for m in g.mainline_moves()]
                if not g.errors and "FEN" not in g.headers and len(moves) >= 30:
                    out[" ".join(moves)] = moves
    return list(out.values())


def cost(infos, depth, turn, banned, coder):
    """What the side to move loses without the banned codes; None if a score is unusable."""
    rows = []
    for i in infos:
        score = i["score"].pov(turn).score() if "score" in i else None
        if score is None or not i.get("pv") or i.get("depth") != depth or i.get("lowerbound") or i.get("upperbound"):
            return None
        rows.append((score, bool(set(coder(i["pv"][0])) & set(banned))))
    if len(rows) < 2:
        return None
    if not rows[0][1]:
        return 0
    others = [s for s, hit in rows if not hit]
    return rows[0][0] - others[0] if others else None


def two(make, item, moves, line, ply, depths=R.DEPTHS):
    """Verdict of the rule TWO on one option."""
    board, left = Q.at(item["fen"], line, ply), []
    if board.legal_moves.count() < 2:
        return dict(NONE)
    with make() as (engine, _):
        for d, g in zip(depths, item["gap_cp"]):
            infos = engine.analyse(board, chess.engine.Limit(depth=d - ply), multipv=2, game=object(), info=chess.engine.INFO_ALL)
            c = cost(infos, d - ply, board.turn, moves, lambda m: R.option_moves(board, m))
            left.append(None if c is None else g - c)
    status = R.judge(item["gap_cp"], left, item["bands_cp"])["status"]
    return {"status": "EXPLAINS" if status == "EXPLAINS" else "NO", "blocked_cp": left}


def separated(make, root, depths=R.DEPTHS):
    """The pair turned so that the first move is better, or its status."""
    fen, pair, gaps, bands = root["fen"], list(root["pair"]), [], []
    with make() as (engine, _):
        for d in depths:
            g, b, lines = R.measure(engine, fen, pair, (d,))
            if g[0] is None or b[0] is None:
                return {"status": "HOLD"}
            if abs(g[0]) <= b[0]:
                return {"status": "NOISE"}
            gaps += g; bands += b
    if sum(gaps) < 0:
        pair, gaps, lines = pair[::-1], [-g for g in gaps], lines[::-1]
    if R.judge(gaps, gaps, bands)["status"] == "NOT_SEPARATED":
        return {"status": "NOISE"}
    return {"status": "SEPARATED", "case": root["case"], "group": root.get("group"), "fen": fen, "pair": pair, "gap_cp": gaps, "bands_cp": bands, "lines": lines}


def later_clock(fen):
    f = fen.split()
    f[4] = str(int(f[4]) + 1)
    return " ".join(f)


def compare(make, root, depths=R.DEPTHS):
    item = separated(make, root, depths)
    if item["status"] != "SEPARATED":
        return item
    found, fakes = R.proposals(chess.Board(item["fen"]), *item["lines"]), C.randoms(item["fen"], item["lines"], item["case"])
    item["options"] = []
    for kind, ply in OPTIONS.items():
        o = found.get(kind)
        if not o:
            continue
        line = item["lines"][0 if o["line"] == "better" else 1]
        fake = fakes.get({"REPLY": "RANDOM_REPLY", "FOLLOW_UP": "RANDOM_FOLLOW"}[kind])
        item["options"].append({"kind": kind, "moves": o["moves"], "san": o["san"], "BAN": Q.ban(make, item, o["moves"], depths), "TWO": two(make, item, o["moves"], line, ply, depths),
                                "AGAIN": Q.ban(make, {**item, "fen": later_clock(item["fen"])}, o["moves"], depths), "NAME": {"status": "EXPLAINS"},
                                "RANDOM": two(make, item, fake, line, ply, depths) if fake else None})
    return item


def once(fen, better, worse, kind, moves, line):
    """Is the result equal when the move is missing only where the line plays it?"""
    import kpk_truth as K
    ban = set(moves)

    def value(board):
        """K.table() knows boards with a pawn, or Black to move; a queen that White may move wins."""
        promoted = board.pieces(chess.QUEEN, True) or board.pieces(chess.ROOK, True)
        return 1 if promoted and board.turn else K.table().value(board)

    def best(board, keep):
        """Result for White over the moves that keep() allows; None if there are none."""
        got = []
        for m in board.legal_moves:
            if keep(board, m):
                board.push(m); got.append(value(board)); board.pop()
        return None if not got else max(got) if board.turn else min(got)

    without = lambda b, m: not ban & set(R.option_moves(b, m))
    board = chess.Board(fen)
    if kind == "REPLY":
        board.push_uci(worse)
        left = best(board, without)
        return left is not None and left == K.result(fen, better)
    board.push_uci(better)
    results, mover = [], not board.turn
    for m in list(board.legal_moves):
        same = m.uci() == line[1]
        board.push(m)
        v = best(board, without) if same else value(board)
        board.pop()
        if v is None:
            return False
        results.append(v)
    return (min(results) if mover else max(results)) == K.result(fen, worse)


def truth(item):
    import kpk_truth as K
    for o in item["options"]:
        o["WHOLE"] = bool(K.explains(item["fen"], *item["pair"], tuple(o["moves"])))
        o["ONCE"] = bool(once(item["fen"], *item["pair"], o["kind"], o["moves"], item["lines"][0]))
    return item


says = lambda o, rule: int(o[rule]["status"] == "EXPLAINS")


def bootstrap(rows, statistic, draws=10000):
    """Percentile interval with pairs resampled."""
    rng, got = random.Random(0), []
    for _ in range(draws):
        x = statistic(rng.choices(rows, k=len(rows)))
        if x is not None:
            got.append(x)
    got.sort()
    return {"mean": statistic(rows), "low": got[int(.025 * len(got))], "high": got[int(.975 * len(got)) - 1]} if got else {"mean": None, "low": None, "high": None}


def endings(rows, draws=10000):
    out = {"pairs": len(rows), "options": sum(len(r["options"]) for r in rows), "truths": {}}
    for t in ("WHOLE", "ONCE"):
        every = [o for r in rows for o in r["options"]]
        table = {}
        for rule in RULES:
            hit = sum(says(o, rule) and o[t] for o in every)
            table[rule] = {"named": sum(says(o, rule) for o in every), "true": sum(o[t] for o in every), "named_and_true": hit, "right": sum(says(o, rule) == o[t] for o in every)}
        # counts per pair make the resampling cheap
        cells = [(sum((says(o, "BAN") == o[t]) - (says(o, "TWO") == o[t]) for o in r["options"]), len(r["options"])) for r in rows]
        d = bootstrap(cells, lambda c: sum(x for x, _ in c) / max(1, sum(n for _, n in c)), draws)
        d["status"] = "HOLD" if len(rows) < 80 else "TWO_ENOUGH" if d["high"] < .05 else "BAN_BETTER" if d["low"] > 0 else "UNCLEAR"
        out["truths"][t] = {"D": d, "rules": table}
    return out


def overlap(cells, i):
    both, either = sum(c[i][0] for c in cells), sum(c[i][1] for c in cells)
    return both / either if either else None


def games_part(rows, draws=10000):
    every = [o for r in rows for o in r["options"]]
    cell = lambda r, x: (sum(says(o, "BAN") & says(o, x) for o in r["options"]), sum(says(o, "BAN") | says(o, x) for o in r["options"]))
    cells = [(cell(r, "AGAIN"), cell(r, "TWO")) for r in rows]
    loss = lambda c: None if overlap(c, 0) is None or overlap(c, 1) is None else overlap(c, 0) - overlap(c, 1)
    out = {"pairs": len(rows), "options": len(every), "J_again": bootstrap(cells, lambda c: overlap(c, 0), draws), "J_two": bootstrap(cells, lambda c: overlap(c, 1), draws), "L": bootstrap(cells, loss, draws)}
    named = sum(says(o, "BAN") for o in every)
    out["L"]["status"] = "HOLD" if len(rows) < 150 or named < 80 else "SAME" if out["L"]["high"] < MARGIN else "DIFFERENT" if out["L"]["low"] > MARGIN else "UNCLEAR"
    count = lambda os: {"options": len(os), "BAN": sum(says(o, "BAN") for o in os), "TWO": sum(says(o, "TWO") for o in os), "AGAIN": sum(says(o, "AGAIN") for o in os),
                        "BAN_only": sum(says(o, "BAN") > says(o, "TWO") for o in os), "TWO_only": sum(says(o, "TWO") > says(o, "BAN") for o in os)}
    out["kinds"] = {k: count([o for o in every if o["kind"] == k]) for k in OPTIONS}
    out["groups"] = {g: count([o for r in rows if r["group"] == g for o in r["options"]]) for g in C.GROUPS}
    out["pairs_with_a_reason"] = {x: sum(any(says(o, x) for o in r["options"]) for r in rows) for x in ("BAN", "TWO", "AGAIN")}
    fakes = [o["RANDOM"] for o in every if o["RANDOM"]]
    out["random"] = {"named": sum(x["status"] == "EXPLAINS" for x in fakes), "of": len(fakes)}
    return out


def use(result):
    kinds = {t: x["D"]["status"] for t, x in result["endings"]["truths"].items()}
    if not all(g["pass"] for g in result["gates"].values()) or "HOLD" in (*kinds.values(), result["games"]["L"]["status"]):
        return "HOLD"
    if set(kinds.values()) == {"TWO_ENOUGH"} and result["games"]["L"]["status"] == "SAME":
        return "RECOMMEND_TWO_LINES"
    return "BAN_IS_NEEDED" if set(kinds.values()) == {"BAN_BETTER"} else "SHOW_BOTH"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the two files")
    p.add_argument("engine", type=Path, help="built by build_castling_engine.py")
    p.add_argument("stock", type=Path, help="unmodified Stockfish 16")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    a = p.parse_args()
    from c3x_explain_two_moves import evaluation_profile
    import kpk_reasons as K
    nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", subprocess.run([str(a.engine), "bench"], capture_output=True, text=True).stderr).group(1))
    gates = {"engine": {"bench": nodes, "pass": nodes == 2593605 and R.capability(a.engine)["pass"]}}
    if not gates["engine"]["pass"]:
        raise ValueError("ENGINE_GATE")
    profile = evaluation_profile("engine-default", threads=1, hash_mib=64)
    make, stock = R.sessions(a.engine, profile), R.sessions(a.stock, profile)
    digest, lock = hashlib.sha256(a.engine.read_bytes()).hexdigest(), threading.Lock()
    saved = F.resume(a.checkpoint, digest)

    def kept(root):
        if (root["case"], "compare") in saved:
            return saved[root["case"], "compare"]
        row = json.loads(json.dumps(compare(make, root)))
        with lock, a.checkpoint.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"engine": digest, "case": root["case"], "repeat": "compare", "row": row}) + "\n")
        return row

    def stream():
        seen = set()
        with make() as (engine, _):
            for key, moves in sorted((C.key_of(SEED, m), m) for m in games(a.source)):
                found = C.candidate(moves, key)
                if found is None or found[0].rsplit(" ", 2)[0] in seen:
                    continue
                seen.add(found[0].rsplit(" ", 2)[0])
                board, played = chess.Board(found[0]), found[1]
                top = engine.analyse(board, chess.engine.Limit(depth=C.DEPTH), multipv=2, game=object())
                best, second = ((i["pv"][0].uci(), i["score"].pov(board.turn).score()) for i in top)
                cp = best[1] if played == best[0] else R.observe(engine, found[0], [chess.Move.from_uci(played)], C.DEPTH)["cp"]
                got = C.classify(best, second, played, cp)
                if got:
                    yield {"case": key, "group": got[0], "fen": found[0], "pair": got[1]}

    roots, waiting, done, asked, spent = stream(), {g: [] for g in C.GROUPS}, [], [], 0
    is_ = lambda x: x["status"] == "SEPARATED"
    with ThreadPoolExecutor(2) as pool:
        for n in range(BATCHES):
            while min(map(len, waiting.values())) < BATCH and (r := next(roots, None)):
                waiting[r["group"]].append(r)
            batch = [r for g in C.GROUPS for r in waiting[g][:BATCH]]
            waiting = {g: v[BATCH:] for g, v in waiting.items()}
            start = time.time()
            done += pool.map(kept, batch); asked += batch
            spent += time.time() - start
            print("batch", n + 1, "pairs", len(done), "separated", sum(map(is_, done)), "minutes", round(spent / 60, 1), flush=True)
            if sum(map(is_, done)) >= WANT or spent > 60 * MINUTES or len(batch) < 2 * BATCH:
                break
        rows = [x for x in done if is_(x)]
        first = [(r, x) for r, x in zip(asked, done) if is_(x)][:5]
        gates["repeat"] = {"pass": all(json.loads(json.dumps(compare(make, r))) == x for r, x in first)}
        plain = lambda x: [two(stock, x, o["moves"], x["lines"][0 if o["kind"] == "FOLLOW_UP" else 1], OPTIONS[o["kind"]]) == o["TWO"] for o in x["options"]]
        gates["stock"] = {"pass": all(all(plain(x)) for _, x in first)}
        K.PER_SIDE = 440
        every = K.pairs()
        ended = list(pool.map(kept, every[320:440] + every[760:880]))
        wanted = {r["case"]: r["pair"] for r in every}
    solved = [truth(x) for x in ended if is_(x) and x["pair"] == wanted[x["case"]]]
    count = lambda xs: {s: sum(x["status"] == s for x in xs) for s in ("NOISE", "HOLD", "SEPARATED")}
    result = {"schema": "c3x-two-lines-v1", "engine_sha256": digest, "pairs": count(done), "solved_pairs": {**count(ended), "right_way": len(solved)}, "minutes": spent / 60,
              "games": games_part(rows), "endings": endings(solved), "gates": gates}
    gates["random"] = {**result["games"]["random"]}
    gates["random"]["pass"] = gates["random"]["named"] <= .05 * max(1, gates["random"]["of"])
    result["use"] = use(result)
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": rows, "solved": solved}, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
