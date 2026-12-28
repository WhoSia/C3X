"""Tell a finished game as the few scenes that decided it.

c3x_move_idea answers, move by move, how a move looked at each depth and which
reply it overlooked. Here the decisive moves become scenes: how the position
stood, why the move was natural, what refutes it and by which tactic, what is
finally lost, what the better move does instead, and whether the opponent
found it in the game. A sacrifice gets its price and its point; a quiet move
gets its plan, found by letting the opponent pass.

Every sentence comes from a search result or from the rules
(c3x_scene_facts). Lines are played out before anything is said about them.
Wording about the player stays "may have"; see HUMAN_IDEAS_20261223.md.
"""
import io

import chess
import chess.pgn

import c3x_better_move as V
import c3x_half_right as H
import c3x_move_idea as M
import c3x_old_threat as T
import c3x_only_reply as O
import c3x_reply_purpose as P
import c3x_scene_facts as F
from c3x_reason_check import recapture

WINNING, LOST_BY, SCENES, PLAN_STEPS, DISAGREE = 200, 80, 7, 3, 100
ERRORS, GOOD = ("MISTAKE", "INACCURACY"), 2


def side(colour):
    return F.SIDE[colour]


def play(board, line):
    b = board.copy(stack=False)
    for uci in line:
        b.push_uci(uci)
    return b


def san_line(board, line, limit=8):
    """Numbered moves, e.g. 21.Qxd7+ Kxd7 22.Bf5+."""
    b, out = board.copy(stack=False), []
    for i, uci in enumerate(line[:limit]):
        m = chess.Move.from_uci(uci)
        number = f"{b.fullmove_number}." if b.turn else f"{b.fullmove_number}..." if i == 0 else ""
        out.append(number + b.san(m))
        b.push(m)
    return " ".join(out)


def extend(engine, board, line, depth=M.DEPTH):
    """Continue a line with the engine so that its result becomes visible."""
    b = play(board, line)
    if b.is_game_over() or not b.legal_moves:
        return list(line)
    best = M.curve(engine, b, list(b.legal_moves), depth)[depth]
    return list(line) + (best[1] if best else [])


def end_value(engine, board, line, out, depth=M.DEPTH):
    """Score of the position where the shown line stops, for the mover.

    The score of the move itself belongs to the start of the line. Lines are
    cut and continued, so the two can disagree (STORY_END_AUDIT_20261223).
    """
    if out["mate_by"] or out["draw"]:
        return None
    b = play(board, line)
    got = M.curve(engine, b, list(b.legal_moves), depth)[depth]
    return None if got is None else got[0] if b.turn == board.turn else -got[0]


def plan(engine, board, move, steps=PLAN_STEPS, depth=8):
    """What the mover would do if the opponent kept passing."""
    b = board.copy(stack=False)
    b.push(move)
    start = F.balance(b, board.turn)
    out = []
    for _ in range(steps):
        if b.is_check() or b.is_game_over():
            break
        b.push(chess.Move.null())
        b = chess.Board(b.fen())
        if not b.is_valid():
            break
        best = M.curve(engine, b, list(b.legal_moves), depth)[depth]
        if best is None:
            break
        m = chess.Move.from_uci(best[1][0])
        out.append(b.san(m))
        b.push(m)
        if b.is_checkmate():
            return {"moves": out, "mate": True, "gain": None}
    return {"moves": out, "mate": False, "gain": F.balance(b, board.turn) - start}


def gift(board, move, line, other_line):
    """What the move gives up, compared with the best alternative.

    Counted at the opponent's second and third turn of each settled line, when
    simple recaptures are over; the piece is named when the reply takes it.
    """
    def low(x):
        b, start, worst = board.copy(stack=False), F.balance(board, board.turn), 0
        for i, uci in enumerate(x[:6]):
            b.push_uci(uci)
            if i in (2, 4):
                worst = min(worst, F.balance(b, board.turn) - start)
        return -worst
    points = low(line) - low(other_line)
    if points < 2 or len(line) < 2:
        return None
    b, reply = play(board, [move.uci()]), chess.Move.from_uci(line[1])
    if not b.is_capture(reply) or not b.piece_at(reply.to_square):
        return None
    # Either the moved piece is taken, or one that was left to its fate.
    return {"points": points, "piece": F.NAMES[b.piece_type_at(reply.to_square)], "left": None if reply.to_square == move.to_square else chess.square_name(reply.to_square)}


LATE_DEPTH, LATE = 20, (18, 19, 20)


def deepen(make, board, r, correct=False):
    """Read a move again to depth 20 when later positions contradict its score.

    correct=True is for a mistake about to be told and for a scene whose own
    lines contradict its scores: then the depth-20 result replaces the old one
    even if no mistake is left of it.
    """
    move = chess.Move.from_uci(r["move"])

    def both(codes=()):
        with make(codes) as (engine, _):
            return M.curve(engine, board, [move], LATE_DEPTH), M.curve(engine, board, M.rivals(board, move), LATE_DEPTH)
    own, other = both()
    gap = M.gaps(own, other)
    if None in gap.values():
        return {**r, "reread": True} if correct else r
    loss = -sum(gap[d] for d in LATE) / len(LATE)
    value, best = own[LATE_DEPTH][0], other[LATE_DEPTH][0]
    kind = "MISTAKE" if max(gap[d] for d in LATE) <= -LOST_BY else "SOUND" if loss <= M.SOUND else "INACCURACY"
    if kind == "MISTAKE" and correct and (value >= M.WON or best <= -M.WON):
        kind = "STILL_WINNING" if value >= M.WON else "ALREADY_LOST"
    if kind != "MISTAKE":
        if not correct:
            return r
        line = other[LATE_DEPTH][1]
        return {**r, "kind": kind, "reread": True, "loss_cp": round(loss), "value_cp": value, "best_other_cp": best, "deep_line": own[LATE_DEPTH][1][:12],
                "other_line": line[:8], "best_other": line[0], "best_other_san": board.san(chess.Move.from_uci(line[0])), "oversight": None, "pull_until": None,
                # A point is a ply of the old line; keep it only if the line still contains it.
                "point": r.get("point") if r.get("point") and own[LATE_DEPTH][1][:r["point"]["ply"] + 1] == r["deep_line"][:r["point"]["ply"] + 1] else None}
    pull = max((d for d in range(3, 18) if gap[d] >= 0 and gap[d - 1] >= 0), default=None)
    out = {**r, "kind": "MISTAKE", "late": r["kind"] != "MISTAKE", "reread": True, "loss_cp": round(loss), "pull_until": pull, "value_cp": own[LATE_DEPTH][0], "best_other_cp": other[LATE_DEPTH][0],
           "seen_from": min(d for d in gap if all(gap[e] <= -loss / 2 for e in gap if e >= d)), "hidden_until": None, "point": None,
           "deep_line": own[LATE_DEPTH][1][:12], "other_line": other[LATE_DEPTH][1][:8], "best_other": other[LATE_DEPTH][1][0],
           "best_other_san": board.san(chess.Move.from_uci(other[LATE_DEPTH][1][0])), "shallow_line": own[pull or 4][1][:6], "oversight": None, "late_gap": gap}
    for ply, b, m in M.turns(board, out["deep_line"], (1, 3, 5)):
        if out["deep_line"][:ply + 1] == out["shallow_line"][:ply + 1]:
            continue
        a, c = both(M.option_moves(b, m))
        after = M.gaps(a, c)
        if None not in after.values() and all(after[d] >= gap[d] + max(M.STEP, loss / 2) for d in LATE):
            out["oversight"] = {**M.named(ply, b, m), "loss_without_cp": round(-sum(after[d] for d in LATE) / len(LATE)), "expected": None}
            break
    return out


def contradicted(rows, i):
    """Did the next two positions show the move to be much worse than thought?"""
    r = rows[i]
    if "value_cp" not in r or r["kind"] == "MISTAKE":
        return False
    seen = []
    for k in (1, 2):
        if i + k < len(rows) and "value_cp" in rows[i + k]:
            x = max(rows[i + k]["value_cp"], rows[i + k]["best_other_cp"])
            seen.append(-x if k == 1 else x)
    return bool(seen) and r["value_cp"] - min(seen) >= 150 and r["value_cp"] > -WINNING


def punished(line, following, cut):
    """True when the opponent played the refuting moves, False when not, None
    when the mover left the line first."""
    for i in range(1, cut + 1):
        if i > len(following) or i >= len(line):
            return None
        if following[i - 1] != line[i]:
            return False if i % 2 else None
    return True


def frames(board, line):
    """Positions along a line for a board view: [{san, fen}], start first."""
    b, out = board.copy(stack=False), [{"san": None, "fen": board.fen()}]
    for uci in line:
        m = chess.Move.from_uci(uci)
        san = san_line(b, [uci])
        b.push(m)
        out.append({"san": san, "fen": b.fen()})
    return out


def key_tactic(board, line, start, against):
    """First forcing motif of the winning side later in the line."""
    b = board.copy(stack=False)
    for i, uci in enumerate(line):
        m = chess.Move.from_uci(uci)
        if i >= start and (i % 2 == 1) == against:
            facts = [f for f in F.motifs(b, m) if f[0] in ("DOUBLE_CHECK", "DISCOVERED_CHECK", "FORK", "DISCOVERED_ATTACK")]
            if facts:
                return {"san": san_line(b, [uci]), "tactic": F.tell(b, m, facts)}
        b.push(m)
    return None


def scene(make, board, r, following, answer=None):
    """Evidence for one decisive move."""
    move = chess.Move.from_uci(r["move"])
    me = board.turn
    s = {"number": f"{board.fullmove_number}{'.' if me else '...'}", "side": side(me), "san": r["san"], "fen": r["fen"], "kind": r["kind"],
         "standing": F.standing_words(board, me), "value_cp": r["value_cp"], "best_cp": r["best_other_cp"], "late": r.get("late", False)}
    last = board.peek() if board.move_stack else None
    s["recapture"] = bool(last and board.is_capture(move) and last.to_square == move.to_square)
    s["takes"] = F.NAMES[board.piece_type_at(move.to_square)] if board.is_capture(move) and board.piece_at(move.to_square) else None
    s["does"] = F.tell(board, move, F.motifs(board, move))
    cut = (r.get("oversight") or {}).get("ply")
    with make() as (engine, _):
        s["line"] = F.settle(board, extend(engine, board, r["deep_line"][:cut + 1] if cut else r["deep_line"][:2]), max(9, (cut or 0) + 3))
        s["other_line"] = F.settle(board, extend(engine, board, r["other_line"][:1]), 7)
        s["plan"] = plan(engine, board, move)
        s["outcome"], s["other_outcome"] = (F.outcome(board, x, me) for x in (s["line"], s["other_line"]))
        s["end_cp"], s["other_end_cp"] = end_value(engine, board, s["line"], s["outcome"]), end_value(engine, board, s["other_line"], s["other_outcome"])
    near = all(not o["mate_by"] and abs(o["material"]) <= 2 for o in (s["outcome"], s["other_outcome"])) and abs(s["outcome"]["material"] - s["other_outcome"]["material"]) <= 1
    s["shape"] = F.shape_words(play(board, s["line"]), play(board, s["other_line"]), me) if near and r["kind"] in ERRORS else []
    s["gift"] = gift(board, move, s["line"], s["other_line"])
    s["frames"], s["other_frames"] = frames(board, s["line"]), frames(board, s["other_line"])
    s["line_san"], s["other_san"] = san_line(board, s["line"], 99), san_line(board, s["other_line"], 99)
    for name, line in (("oversight", s["line"]), ("point", r["deep_line"])):
        k = r.get(name)
        if k:
            b = play(board, line[:k["ply"]])
            m = chess.Move.from_uci(k["uci"])
            s[name] = {"san": k["san"], "ply": k["ply"], "tactic": F.tell(b, m, F.motifs(b, m)), "before": san_line(board, line[:k["ply"]], 99)}
            if name == "oversight" and r.get("late_gap") and not recapture(board, line, k["ply"]):
                s[name]["purpose"] = P.purpose(make, board, move, r["deep_line"], k["ply"], r["late_gap"], LATE)
                s[name]["purpose_text"] = P.words(s[name]["purpose"], b, m)
    s["key"] = key_tactic(board, s["line"], (cut or 0) + 1 if cut else 1, r["kind"] in ERRORS)
    s.update({k: r.get(k) for k in ("pull_until", "seen_from", "hidden_until", "loss_cp", "best_other_san", "threat", "trap")})
    s["shallow_san"] = san_line(board, r["shallow_line"], 5)
    s["found"] = punished(s["line"], following, cut or 1)
    # A different answer that is no mistake itself also punishes the move.
    s["other_way"] = s["found"] is False and answer is not None and answer["kind"] != "MISTAKE"
    # Taking back is the rest of a trade; it is not what the player overlooked.
    if s.get("oversight") and r["kind"] in ERRORS and recapture(board, s["line"], s["oversight"]["ply"]):
        s["oversight"] = None
    # What it runs into, and how the better move stops that (BETTER_MOVE_20261224).
    s["runs_into"], first, by = None, s["line"][1] if s.get("oversight") and s["oversight"]["ply"] == 1 else None, []
    if r["kind"] in ERRORS and not s.get("oversight") and not s["outcome"]["mate_by"]:
        card = V.explain(make, board.fen(), r["best_other"], r["move"])
        s["runs_into"] = V.words({**card, "serves": V.serves(make, card)})
        first = card["reason"]["uci"] if s["runs_into"] else None
        by = (card["reason"]["how"] or {}).get("squares", []) if first else []
    s["only"] = s["let_in"] = None
    if r["kind"] in ERRORS and not s["outcome"]["mate_by"] and not disagree(s["value_cp"], s["end_cp"]):
        with make() as (engine, _):
            card = O.measure(engine, board, move)
            # Is that the only reply that punishes the move (ONLY_REPLY_20261225)?
            s["only"] = None if s["other_way"] else O.words(card, first)
            # Did the move let in the reply told here, by opening a line or leaving a guard
            # (OLD_THREAT_20261228)? Not if the text has just named that guard.
            x = first or (s["line"][1] if len(s["line"]) > 1 else None)
            if x and x == card.get("reply") and card["status"] in ("ONLY", "SEVERAL") and chess.square_name(move.from_square) not in by:
                s["let_in"] = T.words(card, T.judge(engine, board, move, chess.Move.from_uci(x), card["best_cp"], card["loss_cp"]))
    # Was the square or the piece right (HALF_RIGHT_20261228)? Only about the better move told here.
    s["half"] = None
    if r["kind"] in ERRORS and not s["outcome"]["mate_by"] and not contradicts_itself(s):
        with make() as (engine, _):
            card = H.measure(engine, board, move)
        s["half"] = H.words(board, card) if card["better"] == [r["best_other"]] else None
    s["reply_san"] = None
    if following:
        s["reply_san"] = play(board, [r["move"]]).san(chess.Move.from_uci(following[0]))
    return s


def disagree(start, end):
    """Do two scores say something different about who stands better?"""
    return end is not None and standing_of(start) != standing_of(end) and abs(start - end) >= DISAGREE


def contradicts_itself(s):
    """Is the end of a line that the scene shows at odds with the move's score?"""
    return disagree(s["value_cp"], s["end_cp"]) or s["kind"] in ERRORS and disagree(s["best_cp"], s["other_end_cp"])


def standing_of(cp):
    return "이기는" if cp >= WINNING else "지는" if cp <= -WINNING else "팽팽한"


def result_words(s, which):
    """Who is ahead when the shown line ends, and who stands better.

    Material is the count on the board then, not the change along the line. The
    verdict is a search of that last position. If it contradicts the score of
    the move, the text says so instead of letting the line prove the score.
    """
    o, cp, start = (s["outcome"], s["end_cp"], s["value_cp"]) if which == "own" else (s["other_outcome"], s["other_end_cp"], s["best_cp"])
    if o["mate_by"]:
        return f"{o['mate_by']}이 외통으로 이깁니다"
    if o["draw"]:
        return "무승부입니다"
    me, you = s["side"], {"백": "흑", "흑": "백"}[s["side"]]
    ahead = lambda x: me if x >= WINNING else you if x <= -WINNING else None
    leader = None if not o["end"] else me if o["end"] > 0 else you
    lead = f"재료는 {leader}이 {F.loss_words(o['end'])}만큼 앞서" if leader else None
    if cp is None:
        return (f"{lead}지만" if leader else "재료는 같지만") + " 형세는 확인하지 못했습니다"
    better = ahead(cp)
    view = f"{better}이 이기는 국면입니다" if better else "팽팽한 국면입니다"
    text = f"재료는 같고 {view}" if not leader else f"{lead}고 이기는 국면입니다" if leader == better else f"{lead}지만 {view}"
    if disagree(start, cp):
        text += f". 다만 수를 둔 시점의 평가로는 {ahead(start) + '이 이기는' if ahead(start) else '팽팽한'} 국면이었습니다. 두 평가가 엇갈려 결론은 내리지 않습니다"
    return text


def and_form(clause):
    """'...합니다' -> '...하고' for the few verb endings used in shape_words."""
    for a, b in (("생깁니다", "생기고"), ("잃습니다", "잃고"), ("유지합니다", "유지하고"), ("적습니다", "적고"), ("공격받습니다", "공격받고")):
        if clause.endswith(a):
            return clause[:-len(a)] + b
    return clause


def mild(tactic):
    return f" {tactic}." if tactic and tactic != "외통" else ""


def shapes(s):
    return ["재료는 비슷하지만 두 수순의 끝 모양이 다릅니다. 실전 쪽에서는 " + ", ".join([*map(and_form, s["shape"][:-1]), s["shape"][-1]]) + "."] if s["shape"] else []


def does_words(o):
    """What the refutation does: its tactic, and what it threatens or needs (REFUTATION_WORDS_20261224)."""
    return mild(o["tactic"]) + (f" {o['purpose_text']}." if P.second_move(o.get("purpose")) else "")


def tell_mistake(s, fresh):
    before, after = standing_of(s["best_cp"]), standing_of(s["value_cp"])
    p, natural = fresh, []
    half = [s["half"] + "."] if s.get("half") else []
    if s["recapture"]:
        natural.append("방금 들어온 기물을 되잡는 수라 손이 먼저 나가기 쉽습니다")
    elif s["takes"]:
        natural.append(f"{F.with_(s['takes'], '을', '를')} 잡는 수입니다")
    if s["does"] and not s["does"].startswith("지키는"):
        natural.append(s["does"])
    t, q = s["threat"], s["plan"]
    if t:
        natural.append(f"다음에 {M.josa(t['san'], '을', '를')} 두겠다는 위협이 있습니다" + (" (외통)" if t["mate"] else ""))
    elif worth_telling(q):
        natural.append(plan_words(q))
    if s["pull_until"]:
        natural.append(f"{s['shallow_san']}까지만 읽으면 문제가 보이지 않고, 엔진도 깊이 {s['pull_until']}까지는 이 수를 가장 좋게 봅니다")
    p += [". ".join(natural) + "."] if natural else []
    o, told = s.get("oversight"), s.get("runs_into")
    if o:
        lead = f"{o['before']} 다음에 " if o["ply"] > 1 else "상대에게 "
        p.append(f"그러나 {lead}**{M.josa(o['san'], '**이', '**가')} 있습니다.{does_words(o)} {s['line_san']}까지 가면 {result_words(s, 'own')}.")
        second = P.second_move(o.get("purpose"))
        if s["key"] and not mild(o["tactic"]) and not (second and s["key"]["san"].endswith(second)):
            p.append(f"결정타는 {s['key']['san']}입니다. {s['key']['tactic']}.")
    elif s["outcome"]["mate_by"]:
        p.append(f"이 수로는 {s['line_san']}의 외통을 막지 못합니다.")
    elif told:
        p.append(("그러나 " if natural else "") + f"{told} {s['line_san']}까지 가면 {result_words(s, 'own')}.")
    elif result_words(s, "own") == result_words(s, "other"):
        # Two lines with the same end explain nothing; do not recite them.
        p.append(f"엔진은 {s['best_other_san']} 쪽을 약 {s['loss_cp']}cp 더 좋게 봅니다. " +
                 (f"{s['only']}." if s.get("only") else "상대의 응수 하나로 설명되지는 않았고, 두 수순의 끝도 비슷해서 이유는 말하지 않습니다."))
        return p + half + shapes(s)
    else:
        p.append(f"한 수에 무너지는 것은 아니지만 {s['line_san']}까지 가면 {result_words(s, 'own')}.")
    p += [s["let_in"] + "."] if s.get("let_in") else []
    p += [s["only"] + "."] if s.get("only") else []
    p += half
    p.append(f"{M.josa(s['best_other_san'], '이었다면', '였다면')} {s['other_san']}까지 이어져 {result_words(s, 'other')}." +
             (" 이미 어렵지만 더 버틸 수 있었습니다." if before == after == "지는" else ""))
    p += shapes(s)
    if s["reply_san"] and s["other_way"]:
        p.append(f"실전에서 상대는 다른 길인 {M.josa(s['reply_san'], '으로', '로')} 응징했습니다." if s["value_cp"] <= -WINNING else f"실전에서 상대는 {M.josa(s['reply_san'], '으로', '로')} 받았습니다.")
    elif s["reply_san"] and s["found"] is False:
        p.append(f"실전에서 상대는 {M.josa(s['reply_san'], '으로', '로')} 받아 이 기회를 놓쳤습니다." if (o or {}).get("ply", 1) == 1 else "실전에서 상대는 이 수순을 끝까지 찾지 못했습니다.")
    elif s["found"] and (o or told):
        p.append("실전에서 상대는 이 수순을 그대로 찾아냈습니다.")
    return p


def worth_telling(q):
    """A plan builds up before it takes; grabbing what hangs is no plan."""
    if not q["moves"]:
        return False
    if len(q["moves"]) == 1:
        return q["mate"]
    return "x" not in q["moves"][0] and (q["mate"] or (q["gain"] or 0) >= 3)


def changes(r):
    """Does the move change who stands better, by a margin worth the words?"""
    return r["kind"] == "MISTAKE" and r["loss_cp"] >= 150 and standing_of(r["best_other_cp"]) != standing_of(r["value_cp"])


def plan_words(q):
    if len(q["moves"]) == 1:
        return f"상대가 한 번만 쉬면 {M.josa(q['moves'][0], '으로', '로')} " + ("외통입니다" if q["mate"] else f"{F.with_(F.loss_words(q['gain']), '을', '를')} 얻습니다")
    return f"구상은 {', '.join(q['moves'])}입니다. 상대가 막지 않으면 " + ("외통까지 갑니다" if q["mate"] else f"{F.with_(F.loss_words(q['gain']), '을', '를')} 얻습니다")


def tell_good(s, fresh):
    p, g = fresh, s["gift"]
    if g:
        p.append(f"{g['left']} {F.with_(g['piece'], '을', '를')} 지키지 않고 내버려 두는 희생입니다." if g["left"] else f"{F.with_(g['piece'], '을', '를')} 내주는 희생입니다.")
    if s["does"] and not (g and s["does"].startswith("지키는")):
        p.append(s["does"] + ".")
    if s["hidden_until"]:
        p.append(f"깊이 {s['hidden_until']}까지만 읽으면 손해로 보입니다.")
    k = s.get("point")
    if k:
        p.append(f"핵심은 {k['before']} 다음의 **{k['san']}**입니다.{mild(k['tactic'])} 이 수가 없으면 성립하지 않습니다.")
    p.append(f"상대가 가장 잘 받아도 {s['line_san']}까지 가면 {result_words(s, 'own')}.")
    if s["key"] and not (k and mild(k["tactic"])):
        p.append(f"그 가운데 {M.josa(s['key']['san'], '이', '가')} 중요합니다. {s['key']['tactic']}.")
    t, q = s["trap"], s["plan"]
    if t:
        p.append(f"솔깃한 {M.josa(t['bait_san'], '으로', '로')} 받으면 {M.josa(t['san'], '이', '가')} 기다립니다." + (" 실전에서 상대는 바로 그 수를 두었습니다." if s["reply_san"] == t["bait_san"] else ""))
    elif worth_telling(q) and not s["outcome"]["mate_by"]:
        p.append(plan_words(q) + ".")
    return p


def tell_scene(s, said=None):
    """Korean paragraph for a scene; background already given is not repeated."""
    said = set() if said is None else said
    fresh = [x + "." for x in s["standing"] if x not in said]
    said.update(s["standing"])
    title = ("승부를 바꾼 실수" if changes({**s, "best_other_cp": s["best_cp"]}) else "실수") if s["kind"] == "MISTAKE" else "아쉬운 수" if s["kind"] == "INACCURACY" else "희생" if s["gift"] else "깊은 수" if s["hidden_until"] else "좋은 수"
    body = tell_mistake(s, fresh) if s["kind"] in ERRORS else tell_good(s, fresh)
    return f"### {s['number']}{s['san']} — {title}\n\n" + " ".join(body)


def weight(r, board):
    """How much a move deserves a scene, among errors or among good moves.

    A good move needs a price (a sacrifice) or a point (one later move that
    makes it work). That it looked bad at a low depth is not enough: such moves
    once filled 54 of 69 scenes and pushed real errors out
    (ANNOTATOR_MATCH_20261223).
    """
    if r["kind"] in ERRORS:
        return min(r["loss_cp"], 500) + 400 * changes(r)
    if r["kind"] != "SOUND":
        return 0
    g = gift(board, chess.Move.from_uci(r["move"]), r["deep_line"], r["other_line"])
    return (250 + 60 * g["points"] if g else 0) + (40 * r["hidden_until"] + 100 if r.get("hidden_until") and r.get("point") else 0)


def ranking(rows, boards, scenes):
    """The moves to tell: at most GOOD good ones, the rest errors, no filling."""
    rated = sorted(((weight(r, boards[r["index"]]), r) for r in rows if "value_cp" in r), key=lambda x: -x[0])
    good = [r for w, r in rated if w > 0 and r["kind"] not in ERRORS][:min(GOOD, scenes - 1)]
    errors = [r for w, r in rated if w > 0 and r["kind"] in ERRORS][:scenes - len(good)]
    return good + errors


def choose(make, rows, boards, moves, scenes):
    """Scenes of the weightiest moves, in game order.

    Every error is read again to depth 20 before it is told, once: one in five
    is none there (MISTAKES_AT_20_20261223). So is a scene that contradicts
    itself. Then the choice is repeated.
    """
    made = {}
    while True:
        ranked = ranking(rows, boards, scenes)
        again = False
        for r in ranked:
            i = r["index"]
            if r["kind"] in ERRORS and not r.get("reread"):
                rows[i], again = deepen(make, boards[i], r, correct=True), True
                continue
            if i not in made:
                made[i] = scene(make, boards[i], r, moves[i + 1:i + 7], rows[i + 1] if i + 1 < len(rows) else None)
            if contradicts_itself(made[i]) and not rows[i].get("reread"):
                rows[i], again = deepen(make, boards[i], r, correct=True), True
                del made[i]
        if not again:
            return [made[i] for i in sorted(r["index"] for r in ranked)]


def summary(rows, headers):
    """Two or three sentences: who stood how, and which move decided."""
    white = lambda r: r["value_cp"] * (1 if r["white"] else -1)
    real = [r for r in rows if "value_cp" in r]
    if not real:
        return ""
    result = headers.get("Result", "*")
    loser = {"1-0": False, "0-1": True}.get(result)
    turns = [r for r in real if changes(r)]
    text = [f"승부의 흐름은 {len(turns)}번 바뀌었습니다: {', '.join(r['number'] + r['san'] for r in turns)}." if turns else "승부를 뒤집은 큰 실수는 없었습니다."]
    if loser is not None:
        last = [r for r in turns if r["white"] == loser and standing_of(r["value_cp"]) == "지는"]
        if last:
            text.append(f"{side(loser)}의 패착은 **{last[-1]['number']}{last[-1]['san']}**입니다. 그 직전까지는 {standing_of(last[-1]['best_other_cp'])} 국면이었습니다.")
        else:
            worst = max((r for r in real if r["white"] == loser and r["kind"] == "MISTAKE"), key=lambda r: r["loss_cp"], default=None)
            text.append(f"{side(loser)}이 가장 크게 손해 본 수는 **{worst['number']}{worst['san']}**입니다. 다만 그 수 하나로 승부가 뒤집힌 것은 아닙니다." if worst else f"{side(loser)}은 큰 실수를 두지 않았습니다.")
    return " ".join(text)


def request(raw):
    import json
    data = json.loads(raw.decode("utf-8")) if isinstance(raw, bytes) else None
    if not isinstance(data, dict) or not isinstance(data.get("pgn"), str) or set(data) - {"pgn", "scenes"}:
        raise ValueError("STORY_REQUEST")
    return {"pgn": data["pgn"], "scenes": data.get("scenes", SCENES)}


def read_moves(make, moves, board, progress=None):
    """(rows, boards) of a game before any scene is chosen."""
    rows, boards = [], []
    for i, move in enumerate(moves):
        r = M.explain(make, board.fen(), move.uci())
        r.update(index=i, white=board.turn, number=f"{board.fullmove_number}{'.' if board.turn else '...'}")
        rows.append(r); boards.append(board.copy())
        board.push(move)
        if progress:
            progress(i + 1, len(moves))
    return rows, boards


def tell_game(exe, pgn, scenes=SCENES, progress=None):
    from c3x_explain_two_moves import evaluation_profile
    game = chess.pgn.read_game(io.StringIO(pgn))
    if game is None or game.errors or "FEN" in game.headers or not list(game.mainline_moves()):
        raise ValueError("STORY_PGN")
    if type(scenes) is not int or not 1 <= scenes <= 12:
        raise ValueError("STORY_SCENES")
    if not M.capability(exe)["pass"]:
        raise ValueError("REASON_ENGINE_CANNOT_BLOCK")
    make = M.sessions(exe, evaluation_profile("engine-default", threads=1, hash_mib=64))
    moves = list(game.mainline_moves())
    rows, boards = read_moves(make, moves, game.board(), progress)
    for i in range(len(rows)):
        if contradicted(rows, i):
            rows[i] = deepen(make, boards[i], rows[i])
    told = choose(make, rows, boards, [m.uci() for m in moves], scenes)
    title = f"## {game.headers.get('White', '?').strip()} – {game.headers.get('Black', '?').strip()}, {game.headers.get('Date', '?')[:4]} ({game.headers.get('Result', '*')})"
    said, overview = set(), summary(rows, game.headers)
    for s in told:
        s["text"] = tell_scene(s, said)
    text = "\n\n".join([title, overview, *(s["text"] for s in told)])
    return {"schema": "c3x-game-story-v1", "title": title[3:], "summary": overview, "moves": rows, "scenes": told, "learner_markdown": text,
            "scope": "Finite searches of one engine without game history; motives are possibilities. Completed games only."}
