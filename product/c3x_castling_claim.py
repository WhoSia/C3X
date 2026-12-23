"""Is "A over B depends on being able to castle on this wing" supported?

One claim, two counterfactual worlds. For a pair of non-castling moves in the
actual position and one castling right in it, three gaps are searched at
several depths:
  FULL     the position as it is
  WITHOUT  the same position without that right
  BLOCKED  the position as it is, castling by that right never generated
The sentence is issued only if FULL - WITHOUT is beyond search noise with one
sign at every depth, BLOCKED - WITHOUT is not, and at most half of the shift
survives the block. Everything else is withheld with a reason.

Noise is measured, not assumed: 16 worlds (subsets of the rights present,
repeated at later halfmove clocks when there are fewer than four rights), each
with one search over all non-castling moves and one per candidate. The two
scores of the same move in the same world differ only by search path; the
largest difference is the band of that depth.

Blocking needs an engine built with research/active/rule_state/
build_castling_engine.py. A stock engine ignores the switch and would report
"not through castling" for everything, so capability is probed first and a
stock engine is refused.

Scope: finite searches of one engine without game history. The claim is about
this engine's preference, not about which move a person should play.
"""
import os
import subprocess

RIGHTS = "KQkq"
DEPTHS = (14, 15, 16, 17, 18)
PROBE = "r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 9"
PERFT = {"": 43, "K": 42, "KQ": 41}
MIN_WORLDS, KEEP = 8, .5
WING = {"K": "백의 킹사이드", "Q": "백의 퀸사이드", "k": "흑의 킹사이드", "q": "흑의 퀸사이드"}


def edge_evidence(pairs, bands):
    """Label (gap without, gap with) per depth against the band per depth."""
    beyond = lambda values: (all(abs(v) > band["band_cp"] for v, band in zip(values, bands))
                             and len({v > 0 for v in values}) == 1)
    without, with_right = zip(*pairs)
    if beyond(without) and beyond(with_right) and without[0] * with_right[0] < 0:
        return "RESOLVED_REVERSAL"
    return "RESOLVED_SHIFT" if beyond([b - a for a, b in pairs]) else "UNRESOLVED"


def world(fen, rights, clock=0):
    f = fen.split()
    f[2] = "".join(c for c in RIGHTS if c in rights) or "-"
    f[4] = str(int(f[4]) + clock)
    return " ".join(f)


def noise_worlds(fen):
    """16 (rights, clock offset) cells; four rights reproduce the 16-world matrix."""
    present = [c for c in RIGHTS if c in fen.split()[2]]
    if not present:
        raise ValueError("CASTLING_NO_RIGHT")
    subsets = ["".join(c for i, c in enumerate(present) if m >> i & 1) for m in range(1 << len(present))]
    return [(s, clock) for clock in range(16 // len(subsets)) for s in subsets]


def band(cells):
    """cells: (free row, {move: forced row}); None when too few are comparable."""
    noise = [abs(free["cp"] - forced[free["best"]]["cp"]) for free, forced in cells
             if free["exact"] and free["best"] in forced and forced[free["best"]]["exact"]]
    return {"band_cp": max(noise) if len(noise) >= MIN_WORLDS else None, "worlds_measured": len(noise)}


def mean_shift(low, high):
    return sum(b - a for a, b in zip(low, high)) / len(low)


def judge(full, without, blocked, bands):
    """Gaps per depth -> status. Pure; None anywhere is HOLD."""
    if any(b["band_cp"] is None for b in bands):
        return {"status": "HOLD_BAND_UNMEASURED", "kept": None}
    if None in full or None in without:
        return {"status": "HOLD_INCOMPLETE", "kept": None}
    evidence = edge_evidence(list(zip(without, full)), bands)
    if evidence == "UNRESOLVED":
        return {"status": "WITHHELD_NO_RESOLVED_EFFECT", "evidence": evidence, "kept": None}
    if blocked is None or None in blocked:
        return {"status": "HOLD_INCOMPLETE", "evidence": evidence, "kept": None}
    kept = mean_shift(without, blocked) / mean_shift(without, full)
    gone = edge_evidence(list(zip(without, blocked)), bands) == "UNRESOLVED" and kept <= KEEP
    return {"status": "SUPPORTED" if gone else "WITHHELD_SURVIVES_BLOCK", "evidence": evidence, "kept": kept}


def capability(exe):
    """Refuse an engine that does not implement the block, or blocks too much."""
    got = {}
    for block in PERFT:
        run = subprocess.run([str(exe)], input=f"position fen {PROBE}\ngo perft 1\nquit\n", capture_output=True, text=True,
                             timeout=60, env={**os.environ, "C3X_BLOCK": block, "C3X_UPTO": "999"})
        text = run.stdout.partition("Nodes searched:")[2].split()
        got[block] = int(text[0]) if text and text[0].isdigit() else None
    return {"perft": got, "pass": got == PERFT}


def sessions(exe, profile):
    """Factory: block string -> engine context manager."""
    import chess.engine
    from c3x_analysis_application import NativeEngineSessions

    def make(block=""):
        env = {**os.environ, "C3X_BLOCK": block, "C3X_UPTO": "999"}
        return NativeEngineSessions(exe, profile, opener=lambda path, timeout: chess.engine.SimpleEngine.popen_uci(path, timeout=timeout, env=env)).session()
    return make


def observe(engine, fen, moves, depth):
    """One new-game search restricted to moves; score for the side to move."""
    import chess
    import chess.engine
    board = chess.Board(fen)
    info = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=moves, game=object(), info=chess.engine.INFO_ALL)
    score = info["score"].pov(board.turn).score()
    pv = [m.uci() for m in info.get("pv", [])]
    exact = info.get("depth") == depth and score is not None and bool(pv) and not info.get("lowerbound") and not info.get("upperbound")
    return {"cp": score, "best": pv[0] if pv else None, "exact": exact, "pv": pv}


def gaps(engine, fen, pair, depths):
    import chess
    moves = [chess.Move.from_uci(m) for m in pair]
    out = []
    for d in depths:
        a, b = (observe(engine, fen, [m], d) for m in moves)
        out.append(a["cp"] - b["cp"] if a["exact"] and b["exact"] else None)
    return out


def validate(fen, pair):
    import chess
    board = chess.Board(fen)
    if not board.is_valid() or board.castling_xfen() != fen.split()[2]:
        raise ValueError("CASTLING_POSITION")
    if len(pair) != 2 or pair[0] == pair[1]:
        raise ValueError("CASTLING_PAIR")
    moves = [chess.Move.from_uci(m) for m in pair]
    if any(m not in board.legal_moves for m in moves):
        raise ValueError("CASTLING_ILLEGAL_MOVE")
    if any(board.is_castling(m) for m in moves):
        # It does not exist in the world without the right.
        raise ValueError("CASTLING_CANDIDATE_IS_CASTLING")
    return [m for m in board.legal_moves if not board.is_castling(m)]


def bands_for(engine, fen, pair, depths=DEPTHS):
    import chess
    free = validate(fen, pair)
    worlds = [world(fen, r, c) for r, c in noise_worlds(fen)]
    out = []
    for d in depths:
        cells = []
        for w in worlds:
            top = observe(engine, w, free, d)
            forced = {top["best"]: observe(engine, w, [chess.Move.from_uci(top["best"])], d)} if top["best"] in pair else {}
            cells.append((top, forced))
        out.append(band(cells))
    return out


def check(make, fen, pair, depths=DEPTHS):
    """Judge every castling right present; the block runs only if it matters."""
    present = [c for c in RIGHTS if c in fen.split()[2]]
    with make() as (engine, provenance):
        bands = bands_for(engine, fen, pair, depths)
        full = gaps(engine, fen, pair, depths)
        without = {r: gaps(engine, world(fen, fen.split()[2].replace(r, "")), pair, depths) for r in present}
    rows = []
    for r in present:
        verdict, blocked = judge(full, without[r], None, bands), None
        if "evidence" in verdict and verdict["status"] == "HOLD_INCOMPLETE":
            with make(r) as (engine, _):
                blocked = gaps(engine, fen, pair, depths)
            verdict = judge(full, without[r], blocked, bands)
        rows.append({"right": r, "without_cp": without[r], "blocked_cp": blocked, **verdict})
    return {"schema": "c3x-castling-claim-v1", "fen": fen, "pair": list(pair), "depths": list(depths), "full_cp": full,
            "bands": bands, "rights": rows, "engine": provenance,
            "scope": "Finite searches of one engine without game history; not advice and not a reason why castling helps."}


def markdown(report):
    a, b = report["pair"]
    span = lambda v: f"{min(v):+d}~{max(v):+d}" if min(v) != max(v) else f"{v[0]:+d}"
    lines = [f"## 캐슬링 의존성 검사: {a} 대 {b}", f"깊이 {report['depths'][0]}–{report['depths'][-1]}, 점수 차는 {a} − {b}(cp, 둘 차례 기준)입니다."]
    for r in report["rights"]:
        wing = WING[r["right"]]
        if r["status"] == "SUPPORTED":
            lines.append(f"- 이 비교는 **{wing} 캐슬링 가능성에 달려 있습니다.** 점수 차는 지금 {span(report['full_cp'])}, "
                         f"그 캐슬링을 끝까지 둘 수 없으면 {span(r['blocked_cp'])}입니다. 바로 캐슬링해야 한다는 뜻은 아닙니다.")
        elif r["status"] == "WITHHELD_NO_RESOLVED_EFFECT":
            lines.append(f"- {wing} 캐슬링: 탐색 잡음을 넘는 영향이 확인되지 않았습니다.")
        elif r["status"] == "WITHHELD_SURVIVES_BLOCK":
            lines.append(f"- {wing} 캐슬링: 권리를 빼면 점수 차가 달라지지만 캐슬링 수를 막아도 그 차이가 남아, 캐슬링 때문이라고 말하지 않습니다.")
        else:
            lines.append(f"- {wing} 캐슬링: 판단 보류({r['status']}).")
    return "\n".join(lines)


def run(exe, fen, pair, depths=DEPTHS):
    from c3x_explain_two_moves import evaluation_profile
    validate(fen, pair)
    probe = capability(exe)
    if not probe["pass"]:
        raise ValueError("CASTLING_ENGINE_CANNOT_BLOCK")
    report = check(sessions(exe, evaluation_profile("engine-default", threads=1, hash_mib=64)), fen, pair, depths)
    return {**report, "capability": probe, "learner_markdown": markdown(report)}
