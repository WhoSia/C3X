"""What was the idea of a human move, and what did it overlook?

A played move is compared with the best alternative at every depth from 1 to
14. That gives three checkable statements about the move, not about the mind:
  PULL      it looked at least as good as anything else up to depth k
  THREAT    if the opponent passed, one follow-up would win at least 100 cp
            that was not available before the move
  OVERSIGHT an opposing move in the deep line without which the move would be
            (nearly) fine: forbidding it restores at least half of the loss
  TRAP      a reply that looks best to the opponent at low depth costs at least
            150 cp, and one punishing follow-up is what makes it cost that
For a good move that looks bad at first, POINT is the own follow-up without
which it would not work. THREAT, OVERSIGHT, TRAP and POINT are named only when
forbidding that one move changes the result (engine of build_castling_engine).

"The player saw this and missed that" is written, as a possibility, only for
PULL or THREAT together with OVERSIGHT: that combination fits played mistakes
better than equally bad unplayed moves (docs/research/HUMAN_IDEAS_20261223.md,
two studies). A threat or a trap alone does not; both are stated as facts about
the move, not as what the player wanted. That errors tend to look good at low
depth is prior work (Biswas & Regan 2015, depth of satisficing). When neither
pull nor threat is found, the text says so instead of inventing a motive.
Scores are for the mover, clipped to +-1000; finite searches, no history.
"""
import chess
import chess.engine

from c3x_reason_check import option_moves, sessions, capability

DEPTH, DEEP, SHALLOW, THREAT_DEPTH = 14, (12, 13, 14), 10, 10
MISTAKE, SOUND, THREAT, STEP, CAP, WON = 80, 40, 100, 50, 1000, 300
TRAP, TEMPTING, TRAP_DEPTH = 150, range(2, 7), 12


def curve(engine, board, moves, depth=DEPTH):
    """{depth: (cp, line)} from one new search restricted to moves."""
    out = {}
    with engine.analysis(board, chess.engine.Limit(depth=depth), root_moves=moves, game=object(), info=chess.engine.INFO_ALL) as stream:
        for info in stream:
            if "score" in info and info.get("pv") and "depth" in info and not info.get("lowerbound") and not info.get("upperbound"):
                cp = info["score"].pov(board.turn).score(mate_score=100000)
                out[info["depth"]] = (max(-CAP, min(CAP, cp)), [m.uci() for m in info["pv"]])
    # A forced mate can end the search early; its score holds for later depths.
    last = None
    for d in range(1, depth + 1):
        last = out[d] = out.get(d, last)
    return out


def rivals(board, move):
    return [m for m in board.legal_moves if m != move]


def gaps(own, other):
    return {d: own[d][0] - other[d][0] if own[d] and other[d] else None for d in own}


def profile(gap, value=0, best=0):
    """Shape of the played move minus the best alternative, by depth.

    A large loss is no mistake to explain when the move still wins easily or
    when everything loses: people then choose by other criteria.
    """
    if None in gap.values():
        return {"kind": "HOLD"}
    deep = [gap[d] for d in DEEP]
    loss = -sum(deep) / len(deep)
    kind = "MISTAKE" if max(deep) <= -MISTAKE else "SOUND" if loss <= SOUND else "INACCURACY"
    if kind == "MISTAKE" and (value >= WON or best <= -WON):
        kind = "STILL_WINNING" if value >= WON else "ALREADY_LOST"
    pair = lambda ok: max((d for d in range(3, SHALLOW + 1) if ok(gap[d]) and ok(gap[d - 1])), default=None)
    out = {"kind": kind, "loss_cp": round(loss), "pull_until": None, "seen_from": None, "hidden_until": None}
    if kind == "MISTAKE":
        out["pull_until"] = pair(lambda g: g >= 0)
        out["seen_from"] = min(d for d in gap if all(gap[e] <= -loss / 2 for e in gap if e >= d))
    if min(deep) >= 0:
        out["hidden_until"] = pair(lambda g: g <= -MISTAKE)
    return out


def restored(before, after):
    """Does the block give back at least half of the loss at every deep depth?"""
    if None in after.values():
        return False
    loss = -sum(before[d] for d in DEEP) / len(DEEP)
    return all(after[d] >= before[d] + max(STEP, loss / 2) for d in DEEP)


def broken(after):
    return None not in after.values() and all(after[d] <= -STEP for d in DEEP)


def blocked(make, board, move, codes):
    with make(codes) as (engine, _):
        return gaps(curve(engine, board, [move]), curve(engine, board, rivals(board, move)))


def turns(board, line, plies):
    """[(ply, board before, move)] of a line at the given plies."""
    b, out = board.copy(stack=False), []
    for ply, uci in enumerate(line[:max(plies) + 1]):
        m = chess.Move.from_uci(uci)
        if ply in plies:
            out.append((ply, b.copy(stack=False), m))
        b.push(m)
    return out


def named(ply, b, m):
    return {"ply": ply, "uci": m.uci(), "san": b.san(m), "moves": option_moves(b, m)}


def oversight(make, board, move, before, deep, shallow):
    """First opposing move of the deep line whose absence restores the move.

    A reply that the shallow line already contained was not overlooked.
    """
    for ply, b, m in turns(board, deep, (1, 3, 5)):
        if deep[:ply + 1] == shallow[:ply + 1]:
            continue
        after = blocked(make, board, move, option_moves(b, m))
        if restored(before, after):
            return {**named(ply, b, m), "loss_without_cp": round(-sum(after[d] for d in DEEP) / len(DEEP)),
                    "expected": shallow[1] if len(shallow) > 1 else None}
    return None


def point(make, board, move, deep):
    for ply, b, m in turns(board, deep, (2, 4)):
        if broken(blocked(make, board, move, option_moves(b, m))):
            return named(ply, b, m)
    return None


def threat(make, board, move, value):
    """A follow-up that wins if the opponent passes and did not exist before."""
    after = board.copy(stack=False)
    after.push(move)
    if after.is_check() or after.is_game_over():
        return None
    idle = after.copy(stack=False)
    idle.push(chess.Move.null())
    idle = chess.Board(idle.fen())
    if not idle.is_valid() or not idle.legal_moves:
        return None
    with make() as (engine, _):
        best = curve(engine, idle, list(idle.legal_moves), THREAT_DEPTH)[THREAT_DEPTH]
        if best is None or best[0] - value < THREAT:
            return None
        t = chess.Move.from_uci(best[1][0])
        half = best[0] - (best[0] - value) / 2
        if t in board.legal_moves:
            now = curve(engine, board, [t], THREAT_DEPTH)[THREAT_DEPTH]
            if now is None or now[0] > half:
                return None
    others = rivals(idle, t)
    if not others:
        return None
    with make(option_moves(idle, t)) as (engine, _):
        rest = curve(engine, idle, others, THREAT_DEPTH)[THREAT_DEPTH]
    if rest is None or rest[0] > half:
        return None
    return {**named(0, idle, t), "gain_cp": best[0] - value, "mate": idle.san(t).endswith("#")}


def trap(make, board, move):
    """A tempting reply that loses to one follow-up.

    Tempting: the opponent's best move at some depth from 2 to 6. Costly: at
    depths 11 and 12 at least 150 cp worse than the opponent's best reply. The
    punishing follow-up is the next move of that line; forbidding it must give
    back at least half of the cost at both depths.
    """
    after = board.copy(stack=False)
    after.push(move)
    after = chess.Board(after.fen())
    if after.legal_moves.count() < 2:
        return None
    ends = (TRAP_DEPTH - 1, TRAP_DEPTH)
    cost = lambda best, bait: [best[d][0] - bait[d][0] for d in ends]
    with make() as (engine, _):
        best = curve(engine, after, list(after.legal_moves), TRAP_DEPTH)
        if None in best.values():
            return None
        baits = list(dict.fromkeys(best[d][1][0] for d in reversed(TEMPTING)))
        rows = [(b, curve(engine, after, [chess.Move.from_uci(b)], TRAP_DEPTH)) for b in baits if b != best[TRAP_DEPTH][1][0]]
    for uci, line in rows:
        if None in line.values() or min(cost(best, line)) < TRAP or len(line[TRAP_DEPTH][1]) < 2:
            continue
        bait = chess.Move.from_uci(uci)
        ply, b, m = turns(after, line[TRAP_DEPTH][1], (1,))[0]
        with make(option_moves(b, m)) as (engine, _):
            free = curve(engine, after, list(after.legal_moves), TRAP_DEPTH)
            spared = curve(engine, after, [bait], TRAP_DEPTH)
        if None in free.values() or None in spared.values():
            continue
        if all(new <= old / 2 for new, old in zip(cost(free, spared), cost(best, line))):
            return {"bait": uci, "bait_san": after.san(bait), **named(ply, b, m), "cost_cp": round(sum(cost(best, line)) / 2),
                    "best_reply_san": after.san(chess.Move.from_uci(best[TRAP_DEPTH][1][0]))}
    return None


def explain(make, fen, uci, traps=True):
    """traps=False looks for a trap only behind mistakes (surveys)."""
    board, move = chess.Board(fen), chess.Move.from_uci(uci)
    if not board.is_valid() or move not in board.legal_moves:
        raise ValueError("IDEA_POSITION")
    out = {"fen": fen, "move": uci, "san": board.san(move)}
    if board.legal_moves.count() < 2:
        return {**out, "kind": "FORCED"}
    with make() as (engine, _):
        own, other = curve(engine, board, [move]), curve(engine, board, rivals(board, move))
    gap = gaps(own, other)
    out.update(profile(gap, *(c[DEPTH][0] if c[DEPTH] else 0 for c in (own, other))), gap_cp=gap)
    if out["kind"] == "HOLD":
        return out
    best = chess.Move.from_uci(other[DEPTH][1][0])
    out.update(value_cp=own[DEPTH][0], best_other_cp=other[DEPTH][0], best_other=best.uci(), best_other_san=board.san(best), deep_line=own[DEPTH][1][:12], other_line=other[DEPTH][1][:8])
    look = out["pull_until"] or 4
    out["shallow_line"] = own[look][1][:6]
    out["threat"] = threat(make, board, move, own[THREAT_DEPTH][0])
    out["trap"] = trap(make, board, move) if traps or out["kind"] == "MISTAKE" else None
    if out["kind"] == "MISTAKE":
        out["oversight"] = oversight(make, board, move, gap, own[DEPTH][1], own[look][1])
    if out["hidden_until"]:
        out["point"] = point(make, board, move, own[DEPTH][1])
    return out


def sans(fen, line):
    b, out = chess.Board(fen), []
    for uci in line:
        m = chess.Move.from_uci(uci)
        out.append(b.san(m)); b.push(m)
    return out


def josa(san, closed, open_):
    """Particle after a move as it is read aloud in Korean."""
    last = san[-1]
    # "으로" also becomes "로" after a final rieul: 1, 7, 8 (il, chil, pal).
    vowel = last not in "13678QN" or closed.endswith("으로") and last in "178"
    return san + (open_ if vowel else closed)


def comment(r):
    """Korean comment for one move, or None when there is nothing to say."""
    t, s = r.get("threat"), r.get("trap")
    aims = []
    if t:
        aims.append(f"{josa(t['san'], '을', '를')} 위협합니다" + ("(외통)." if t["mate"] else "."))
    if s:
        aims.append(f"상대가 솔깃한 {josa(s['bait_san'], '으로', '로')} 받으면 {josa('**' + s['san'], '**으로', '**로')} 벌합니다(약 {s['cost_cp']}cp).")
    if r["kind"] == "MISTAKE":
        o, pull = r.get("oversight"), r["pull_until"]
        text = [f"**{r['san']}** (실수, 약 {r['loss_cp']}cp. 더 나은 수: {r['best_other_san']})", *aims]
        if pull:
            text.append(f"깊이 {pull}까지는 가장 좋은 수로 보입니다. 그때 보이던 수순: {' '.join(sans(r['fen'], r['shallow_line'][:4]))}.")
        if o:
            text.append(f"상대의 {josa('**' + o['san'], '**이', '**가')} 이 수를 무너뜨립니다(깊이 {r['seen_from']}부터 드러남). 그 수만 없었다면 손해는 {max(0, o['loss_without_cp'])}cp입니다.")
        # Only this combination fitted played mistakes better than equally bad
        # unplayed moves in both studies; a threat or a trap alone did not.
        if (t or pull) and o:
            seen = josa(t["san"], "을", "를") if t else "위 수순을"
            text.append(f"→ {seen} 보고 두었고 {josa(o['san'], '을', '를')} 놓쳤을 수 있습니다.")
        elif not aims and not pull:
            text.append("얕게 보아도 좋아 보이지 않고 뚜렷한 위협도 없어서, 무엇을 보고 두었는지는 말할 수 없습니다.")
        elif not o:
            text.append("무엇을 놓쳤는지는 한 수로 특정되지 않습니다.")
        return " ".join(text)
    if r.get("hidden_until"):
        p = r.get("point")
        text = [f"**{r['san']}** (깊은 수). 깊이 {r['hidden_until']}까지는 손해로 보이지만 더 읽으면 가장 좋은 수입니다."]
        text.append(f"성립하는 이유는 나중의 **{p['san']}**입니다. 그 수가 없으면 성립하지 않습니다." if p else "어느 한 수 덕분이라고 특정하지는 못했습니다.")
        return " ".join(text + aims)
    if r["kind"] in ("STILL_WINNING", "SOUND", "INACCURACY") and aims:
        return f"**{r['san']}**: " + " ".join(aims)
    return None


def annotate(exe, pgn, side="both", first=1):
    """Comments for a whole game (standard start, main line)."""
    import io
    import chess.pgn
    from c3x_explain_two_moves import evaluation_profile
    game = chess.pgn.read_game(io.StringIO(pgn))
    if game is None or game.errors or "FEN" in game.headers:
        raise ValueError("IDEA_PGN")
    if side not in ("white", "black", "both"):
        raise ValueError("IDEA_SIDE")
    if not capability(exe)["pass"]:
        raise ValueError("REASON_ENGINE_CANNOT_BLOCK")
    make = sessions(exe, evaluation_profile("engine-default", threads=1, hash_mib=64))
    board, rows, text = game.board(), [], []
    for move in game.mainline_moves():
        if side in ("both", "white" if board.turn else "black") and board.fullmove_number >= first:
            r = explain(make, board.fen(), move.uci())
            r["number"] = f"{board.fullmove_number}{'.' if board.turn else '...'}"
            r["comment"] = comment(r)
            rows.append(r)
            if r["comment"]:
                text.append(f"- {r['number']} {r['comment']}")
        board.push(move)
    title = f"## {game.headers.get('White', '?').strip()} – {game.headers.get('Black', '?').strip()}, {game.headers.get('Date', '?')[:4]}"
    return {"schema": "c3x-move-ideas-v1", "moves": rows, "learner_markdown": "\n".join([title, *text]),
            "scope": "Finite searches of one engine without game history. Motives are hypotheses."}
