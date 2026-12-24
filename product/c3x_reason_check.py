"""Why is A better than B here? Name a move only if forbidding it closes the gap.

The two principal variations propose reasons: the reply that meets the worse
move, the follow-up of the better move, a pawn break, castling. Each proposal
is one concrete move, or for a pawn push every push to that square. The engine
then searches both candidates again with that move forbidden for the whole
line below the root. If at every depth the gap falls beyond search noise and
to at most half, the move explains the comparison; otherwise it is not named as
the reason, however prominent it is in the variation.

Only when none of these explains it, `why` asks further: the next moves of the
same side in each line, and the first reply together with the one the engine
plays instead of it. In 225 such comparisons they explained 30% and 29%, equal
bans on random moves 6% and 7%; Stockfish 17.1 confirmed 77% and 72%
(FRESH_SILENCES_20261224). A reply and a
follow-up forbidden together did no better than chance and are not tried.

For an early move that explains the gap `why` also asks what the move does:
whether its line ends with more material and which move it prepares
(c3x_move_strength).

Noise: the same position at eight halfmove clocks; one search restricted to
the two candidates against the separate search of the one it prefers. The
largest difference is the band of that depth.

Needs the engine of research/active/rule_state/build_castling_engine.py; an
engine that ignores the switch is refused. Scope: finite searches of one
engine without game history. "Explains" is about this engine's gap. Other
moves may explain it too, and a reason may be missing from the variations.
"""
import os
import subprocess
from math import isfinite

from c3x_castling_claim import PROBE, edge_evidence, mean_shift, observe, world

DEPTHS = (12, 13, 14, 15)
CLOCKS, HALF, BREAK_PLIES, CASTLE_PLIES, ANSWERED = range(8), .5, 10, 16, 50
FAMILIES = ("REPLY", "FOLLOW_UP", "BREAK", "CASTLING")


def code(board, move):
    """Engine name of a move: colour, piece, from, to; castling takes the rook."""
    import chess
    to = move.to_square
    if board.is_castling(move):
        rank = chess.square_rank(move.from_square)
        to = chess.square(7 if chess.square_file(to) == 6 else 0, rank)
    piece = board.piece_at(move.from_square)
    return ("w" if piece.color else "b") + piece.symbol().upper() + chess.square_name(move.from_square) + chess.square_name(to)


def recapture(board, line, ply):
    """Does line[ply] take back on the square where the move before it took?

    Without it one side would win a piece for nothing, so forbidding it closes
    almost any gap: that is the rest of a trade, not a reason. Found by reading
    45 told reasons on 2026-12-24; no control and no second engine had objected.
    """
    import chess
    if ply < 1 or len(line) <= ply:
        return False
    b = board.copy(stack=False)
    for uci in line[:ply - 1]:
        b.push(chess.Move.from_uci(uci))
    before, move = chess.Move.from_uci(line[ply - 1]), chess.Move.from_uci(line[ply])
    took = b.is_capture(before)
    b.push(before)
    return took and b.is_capture(move) and move.to_square == before.to_square


def is_break(board, move):
    """A pawn push that attacks an enemy pawn."""
    import chess
    piece = board.piece_at(move.from_square)
    if piece.piece_type != chess.PAWN or board.is_capture(move):
        return False
    hits = chess.BB_PAWN_ATTACKS[piece.color][move.to_square]
    return bool(hits & board.pieces_mask(chess.PAWN, not piece.color))


def pushes(colour, to):
    """Codes of the one- and two-step pushes that reach a square."""
    import chess
    step, rank = (-8, 3) if colour else (8, 4)
    origins = [to + step] + ([to + 2 * step] if chess.square_rank(to) == rank else [])
    return [("wP" if colour else "bP") + chess.square_name(s) + chess.square_name(to) for s in origins]


def option_moves(board, move):
    """Codes to forbid: a pawn push is blocked by target, so c6-c5 cannot stand in for c7-c5."""
    import chess
    if board.piece_type_at(move.from_square) == chess.PAWN and chess.square_file(move.from_square) == chess.square_file(move.to_square):
        return pushes(board.turn, move.to_square)
    return [code(board, move)]


def proposals(board, better, worse):
    """{family: option} from the lines of the better and the worse move."""
    import chess
    out = {}
    for name, line in (("better", better), ("worse", worse)):
        b = board.copy(stack=False)
        for ply, uci in enumerate(line):
            move = chess.Move.from_uci(uci)
            if move not in b.legal_moves:
                raise ValueError("REASON_ILLEGAL_LINE")
            item = {"line": name, "ply": ply, "uci": uci, "san": b.san(move), "side": "white" if b.turn else "black", "moves": option_moves(b, move)}
            if ply == 1 and name == "worse":
                out["REPLY"] = item
            if ply == 2 and name == "better":
                out["FOLLOW_UP"] = item
            if 1 <= ply <= CASTLE_PLIES and b.is_castling(move):
                out.setdefault("CASTLING", item)
            if 1 <= ply <= BREAK_PLIES and is_break(b, move):
                out.setdefault("BREAK", item)
            b.push(move)
    return out


LATER = (("LATER_REPLY", "worse", (3, 5)), ("LATER_FOLLOW", "better", (4, 6)))


def later(board, better, worse):
    """{(family, ply): option}: the same side's next moves deeper in each line."""
    import chess
    out = {}
    for family, name, plies in LATER:
        b = board.copy(stack=False)
        for ply, uci in enumerate((better if name == "better" else worse)[:max(plies) + 1]):
            move = chess.Move.from_uci(uci)
            if move not in b.legal_moves:
                raise ValueError("REASON_ILLEGAL_LINE")
            if ply in plies:
                out[family, ply] = {"line": name, "ply": ply, "uci": uci, "san": b.san(move), "side": "white" if b.turn else "black", "moves": option_moves(b, move), "fen": b.fen()}
            b.push(move)
    return out


def measured(*rows):
    """Every row has numbers only, and at least one."""
    return all(row and all(type(x) in (int, float) and isfinite(x) for x in row) for row in rows)


def judge(full, blocked, bands):
    """Gaps per depth, better minus worse, without and with the block.

    EXPLAINS asks for half at every depth, not on average (until 2026-12-23 the
    average was enough); `kept` stays the average share that is left.
    """
    if not measured(full, bands) or len(full) != len(bands):
        return {"status": "HOLD_INCOMPLETE", "kept": None}
    limits = [{"band_cp": b} for b in bands]
    if any(g <= b for g, b in zip(full, bands)):
        return {"status": "NOT_SEPARATED", "kept": None}
    if blocked is None or not measured(blocked) or len(blocked) != len(full):
        return {"status": "HOLD_INCOMPLETE", "kept": None}
    kept = sum(blocked) / sum(full)
    halved = all(b <= HALF * g for b, g in zip(blocked, full))
    moved = edge_evidence(list(zip(blocked, full)), limits).startswith("RESOLVED") and mean_shift(blocked, full) > 0
    return {"status": "EXPLAINS" if moved and halved else "CONTRIBUTES" if moved else "NO_RESOLVED_EFFECT", "kept": kept}


def capability(exe):
    """Reply counts must drop exactly as an independent move generator says."""
    import chess
    block = "bPd6d5"
    board, free, kept = chess.Board(PROBE), 0, 0
    for m in list(board.legal_moves):
        board.push(m)
        replies = [code(board, r) for r in board.legal_moves]
        free += len(replies)
        kept += len(replies) if board.is_check() else sum(r != block for r in replies)
        board.pop()
    expected = {"free": free, "blocked": kept, "root": board.legal_moves.count()}
    got = {}
    for name, moves, depth in (("free", "", 2), ("blocked", block, 2), ("root", "wPa2a3", 1)):
        run = subprocess.run([str(exe)], input=f"position fen {PROBE}\ngo perft {depth}\nquit\n", capture_output=True, text=True,
                             timeout=60, env={**os.environ, "C3X_BLOCK": "", "C3X_BLOCK_MOVES": moves, "C3X_BLOCK_FROM": "1"})
        text = run.stdout.partition("Nodes searched:")[2].split()
        got[name] = int(text[0]) if text and text[0].isdigit() else None
    return {"expected": expected, "got": got, "pass": got == expected and free != kept}


def sessions(exe, profile):
    """Factory: list of blocked move codes -> engine context manager."""
    import chess.engine
    from c3x_analysis_application import NativeEngineSessions

    def make(moves=()):
        env = {**os.environ, "C3X_BLOCK": "", "C3X_BLOCK_MOVES": ",".join(moves), "C3X_BLOCK_FROM": "1"}
        return NativeEngineSessions(exe, profile, opener=lambda path, timeout: chess.engine.SimpleEngine.popen_uci(path, timeout=timeout, env=env)).session()
    return make


def gap(a, b):
    return a["cp"] - b["cp"] if a["exact"] and b["exact"] else None


def measure(engine, fen, pair, depths):
    """(gaps, bands, lines at the last depth) with nothing blocked."""
    import chess
    moves = [chess.Move.from_uci(m) for m in pair]
    gaps, bands = [], []
    for d in depths:
        noise = []
        for clock in CLOCKS:
            w = world(fen, fen.split()[2], clock)
            single = [observe(engine, w, [m], d) for m in moves]
            both = observe(engine, w, moves, d)
            if clock == 0:
                gaps.append(gap(*single))
                lines = [s["pv"] for s in single]
            own = single[pair.index(both["best"])] if both["best"] in pair else None
            noise.append(abs(both["cp"] - own["cp"]) if own and both["exact"] and own["exact"] else None)
        bands.append(None if None in noise else max(noise))
    return gaps, bands, lines


def blocked_gaps(make, fen, pair, moves, depths):
    import chess
    pair = [chess.Move.from_uci(m) for m in pair]
    with make(moves) as (engine, _):
        return [gap(*(observe(engine, fen, [m], d) for m in pair)) for d in depths]


def second_reply(make, fen, worse, reply, depth):
    """The engine's answer to the worse move when `reply` (codes) is forbidden."""
    import chess
    with make(reply) as (engine, _):
        line = observe(engine, fen, [chess.Move.from_uci(worse)], depth)["pv"]
    board = chess.Board(fen)
    board.push_uci(worse)
    if len(line) < 2 or chess.Move.from_uci(line[1]) not in board.legal_moves:
        return None
    move = chess.Move.from_uci(line[1])
    moves = option_moves(board, move)
    return None if set(moves) & set(reply) else {"uci": line[1], "san": board.san(move), "moves": moves}


def further(make, report, depths=DEPTHS):
    """What to try when no single early move explains the gap: a list of options."""
    import chess
    fen, pair, tried = report["fen"], [report["better"], report["worse"]], {tuple(r["moves"]) for r in report["reasons"].values()}
    options = []
    for (family, _), o in later(chess.Board(fen), *report["lines"]).items():
        if tuple(o["moves"]) not in tried:
            tried.add(tuple(o["moves"]))
            options.append({**o, "family": family})
    first = report["reasons"].get("REPLY")
    second = first and second_reply(make, fen, pair[1], first["moves"], depths[-1])
    if second:
        options.append({"family": "TWO_REPLIES", "line": "worse", "ply": 1, "uci": first["uci"], "san": first["san"], "side": first["side"],
                        "moves": first["moves"] + second["moves"], "second": second})
    for o in options:
        o["blocked_cp"] = blocked_gaps(make, fen, pair, o["moves"], depths)
        o.update(judge(report["gap_cp"], o["blocked_cp"], report["bands_cp"]))
    return options


def fate(make, fen, better, codes, depths=DEPTHS):
    """What became of the reply to the worse move once the better move is played.

    GONE: it cannot be played. ANSWERED: it can, but at every depth it costs the
    opponent at least ANSWERED cp against his best other move. STILL_GOOD: at
    every depth it costs less. UNCLEAR: the depths disagree.
    """
    import chess
    board = chess.Board(fen)
    board.push_uci(better)
    same = [m for m in board.legal_moves if code(board, m) in codes]
    if not same:
        return {"fate": "GONE", "cost_cp": None}
    others = [m for m in board.legal_moves if m not in same]
    if not others:
        return {"fate": "STILL_GOOD", "cost_cp": None}
    with make() as (engine, _):
        cost = [gap(observe(engine, board.fen(), others, d), observe(engine, board.fen(), same, d)) for d in depths]
    if None in cost:
        return {"fate": "HOLD_INCOMPLETE", "cost_cp": cost}
    return {"fate": "ANSWERED" if min(cost) >= ANSWERED else "STILL_GOOD" if max(cost) < ANSWERED else "UNCLEAR", "cost_cp": cost}


def validate(fen, pair):
    import chess
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("REASON_POSITION")
    if len(pair) != 2 or pair[0] == pair[1] or any(chess.Move.from_uci(m) not in board.legal_moves for m in pair):
        raise ValueError("REASON_PAIR")
    return board


def explained(options):
    """A recapture closes the gap but explains nothing."""
    return any(o["status"] == "EXPLAINS" and not o.get("recapture") for o in options)


def check(make, fen, pair, depths=DEPTHS, deeper=False):
    """deeper: also ask what an explaining move does, or try further() when none explains. Surveys leave it off."""
    board, pair = validate(fen, pair), list(pair)
    with make() as (engine, provenance):
        full, bands, lines = measure(engine, fen, pair, depths)
    if None not in full and sum(full) < 0:
        pair, full, lines = pair[::-1], [-g for g in full], lines[::-1]
    report = {"schema": "c3x-reason-check-v1", "fen": fen, "better": pair[0], "worse": pair[1], "san": [board.san(board.parse_uci(m)) for m in pair],
              "depths": list(depths), "gap_cp": full, "bands_cp": bands, "lines": lines, "engine": provenance, "reasons": {},
              "scope": "Finite searches of one engine without game history. A named move closes this engine's gap when forbidden; other reasons may exist."}
    first = judge(full, full, bands)["status"]
    report["status"] = first if first in ("HOLD_INCOMPLETE", "NOT_SEPARATED") else "SEPARATED"
    if report["status"] == "SEPARATED":
        done = {}
        for family, option in proposals(board, *lines).items():
            key = tuple(option["moves"])
            done[key] = done.get(key) or blocked_gaps(make, fen, pair, key, depths)
            report["reasons"][family] = {**option, "blocked_cp": done[key], **judge(full, done[key], bands),
                                         "recapture": recapture(board, lines[0 if option["line"] == "better" else 1], option["ply"])}
        reply = report["reasons"].get("REPLY")
        if reply and reply["status"] == "EXPLAINS":
            reply["after_better"] = fate(make, fen, pair[0], reply["moves"], depths)
        if deeper and not explained(report["reasons"].values()):
            report["further"] = further(make, report, depths)
        elif deeper:
            import c3x_move_strength
            asked = {}
            for r in report["reasons"].values():
                if r["status"] == "EXPLAINS" and not r["recapture"]:
                    key = tuple(r["moves"])
                    asked[key] = asked.get(key) or c3x_move_strength.explain(make, report, r, depths)
                    r["strength"] = asked[key]
    return report


SAY = {"REPLY": "상대의 응수 {san}", "FOLLOW_UP": "이어지는 {san}", "BREAK": "{side} 폰 돌파 {san}", "CASTLING": "{side} 캐슬링 {san}"}
SIDE = {"white": "백의", "black": "흑의"}


def sentence(family, reason, report):
    mean = lambda v: round(sum(v) / len(v))
    name = SAY[family].format(san=reason["san"], side=SIDE[reason["side"]])
    a, b = report["san"]
    text = {"EXPLAINS": f"**{name}**: {a}와 {b}의 차이를 설명합니다. 이 수를 둘 수 없으면 차이가 {mean(report['gap_cp']):+d}cp에서 {{}}cp가 됩니다.",
            "CONTRIBUTES": f"{name}: 차이의 일부입니다({mean(report['gap_cp']):+d}cp에서 {{}}cp)."}
    if reason["status"] not in text:
        return f"{name}: 판단 보류."
    after = reason.get("after_better") or {}
    more = {"GONE": f" {a} 뒤에는 이 수를 둘 수 없습니다.",
            "ANSWERED": f" {a} 뒤에 이 수를 두면 상대가 약 {mean(after['cost_cp'])}cp 손해를 봅니다." if after.get("fate") == "ANSWERED" else "",
            "STILL_GOOD": f" 이 수는 {a} 뒤에도 상대의 좋은 수입니다. 달라지는 것은 그 뒤의 결과입니다."}.get(after.get("fate"), "")
    if reason.get("strength"):
        from c3x_move_strength import words
        more += (" " + words(reason["strength"])).rstrip()
    return text[reason["status"]].format(f"{mean(reason['blocked_cp']):+d}") + more


def further_sentence(option, report):
    mean = lambda v: round(sum(v) / len(v))
    a, b = report["san"]
    change = f"차이가 {mean(report['gap_cp']):+d}cp에서 {mean(option['blocked_cp']):+d}cp가 됩니다."
    if option["family"] == "TWO_REPLIES":
        first, second = option["san"], option["second"]["san"]
        return f"**응수 두 가지, {first}와 {second}**: {b} 뒤에 상대는 {first} 대신 {second}(으)로도 응할 수 있습니다. {first}만 막으면 {second}이(가) 그 자리를 대신하고, 둘 다 둘 수 없으면 {change}"
    n, who = option["ply"] // 2 + 1, "상대의" if option["line"] == "worse" else "이쪽의"
    return f"**{b if option['line'] == 'worse' else a} 수순에서 {who} {n}번째 수 {option['san']}**: 바로 다음 수가 아니라 이 수가 차이를 설명합니다. 이 수를 둘 수 없으면 {change}"


def markdown(report):
    a, b = report["san"]
    out = [f"## 왜 {a}이(가) {b}보다 나은가"]
    if report["status"] == "NOT_SEPARATED":
        return "\n".join(out + ["두 수의 차이가 탐색 잡음보다 뚜렷하지 않습니다. 이유를 만들어 내지 않습니다."])
    if report["status"] != "SEPARATED":
        return "\n".join(out + ["같은 깊이의 유한한 점수를 얻지 못해 판단을 보류합니다."])
    seen, order, rejected, trades = set(), ("EXPLAINS", "CONTRIBUTES", "NO_RESOLVED_EFFECT", "HOLD_INCOMPLETE"), [], []
    for family, r in sorted(report["reasons"].items(), key=lambda x: (order.index(x[1]["status"]), FAMILIES.index(x[0]))):
        if tuple(r["moves"]) not in seen:
            seen.add(tuple(r["moves"]))
            if r.get("recapture"):
                trades.append(r["san"])
            elif r["status"] == "NO_RESOLVED_EFFECT":
                rejected.append(r["san"])
            else:
                out.append("- " + sentence(family, r, report))
    named = set()
    for option in report.get("further", ()):
        if option["status"] == "EXPLAINS":
            out.append("- " + further_sentence(option, report))
            named |= {option["san"], option.get("second", option)["san"]}
        elif option["family"] != "TWO_REPLIES" and option["status"] == "NO_RESOLVED_EFFECT" and option["san"] not in rejected:
            rejected.append(option["san"])
    if not explained([*report["reasons"].values(), *report.get("further", ())]):
        out.append("살펴본 수 가운데 이 차이를 혼자 설명하는 것은 없습니다. 두 수순에 나오지 않은 수가 이유이거나, 여러 수에 걸친 계획이거나, 다른 수로도 같은 목적을 이룰 수 있거나, 작은 이점이 겹쳤을 수 있습니다.")
    rejected = [san for san in rejected if san not in named]
    if trades:
        out.append(f"(되잡는 수는 교환의 나머지일 뿐이라 이유로 치지 않습니다: {', '.join(trades)})")
    if rejected:
        out.append(f"(막아도 차이가 뚜렷이 줄지 않은 수: {', '.join(rejected)})")
    return "\n".join(out)


def run(exe, fen, pair, depths=DEPTHS):
    from c3x_bishop_colour import check as colour_check, sentences
    from c3x_explain_two_moves import evaluation_profile
    validate(fen, pair)
    probe = capability(exe)
    if not probe["pass"]:
        raise ValueError("REASON_ENGINE_CANNOT_BLOCK")
    report = check(sessions(exe, evaluation_profile("engine-default", threads=1, hash_mib=64)), fen, pair, depths, deeper=True)
    report["bishop_colour"] = colour_check(exe, fen, [report["better"], report["worse"]])
    text = "\n".join([markdown(report), *("- " + s for s in sentences(report["bishop_colour"], report))])
    return {**report, "capability": probe, "learner_markdown": text}
