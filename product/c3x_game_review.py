"""P8: whole-game review, using bounded native searches, not a calibrated classifier."""
from __future__ import annotations

import chess
from c3x_pgn_import import parse_pgn_text
from c3x_comparison_identity import ComparisonIdentity, EvidenceReceipt
from c3x_candidate_hypotheses import HypothesisComposer,markdown as hypothesis_markdown,summarize_text
from c3x_counterfactual_graph import CounterfactualGraph,edge_text,conflict_text,markdown as graph_markdown
from c3x_relational_contrast import RelationalContrast,markdown as relation_markdown
from c3x_legal_relation_responses import LegalRelationResponses,markdown as legal_response_markdown
from c3x_strategy_narrative import narrative, markdown as narrative_markdown
from c3x_strategy_timeline import build as build_timeline, markdown as timeline_markdown
from c3x_rival_scout import select_distinct_rival
from c3x_explain_two_moves import root_analysis, generate, make_markdown
from c3x_concept_contrast import contrast, markdown_append, DESCRIPTIONS, METRIC_LIMITS, format_concept_value

SCHEMA = "c3x-game-review-v1"
SCAN_DEPTH = 8
MAX_CARDS = 10


def exact_cp(record):
    value = record["mover_cp_or_null_if_mate"]
    return value if type(value) is int and record["bound"] == "none" else None


def line_frames(board, pv):
    """Server-side legal replay, retaining full history, not a JS chess implementation."""
    b = board.copy(stack=True)
    out = []
    for token in pv:
        move = chess.Move.from_uci(token)
        if b.is_game_over(claim_draw=False) or move not in b.legal_moves:
            raise ValueError("P8_ILLEGAL_PV")
        san = b.san(move)
        b.push(move)
        out.append({"san": san, "uci": token, "fen": b.fen(en_passant="fen")})
    return out


def choose_cards(rows, limit):
    """Outcome-informed product triage, NOT prospective scientific admission."""
    eligible = [r for r in rows if r["status"] == "COMPARED"]
    chosen = []
    def take(bucket, key, quota, reason):
        for row in sorted(bucket, key=key):
            if len(chosen) >= limit or quota <= 0:
                break
            if any(x[0]["ply"] == row["ply"] for x in chosen):
                continue
            chosen.append((row, reason))
            quota -= 1
    quiet = [r for r in eligible if r["quiet"] and r["gap_cp"] is not None
             and 30 <= abs(r["gap_cp"]) <= 100]
    large = [r for r in eligible if r["gap_cp"] is not None and r["gap_cp"] >= 100]
    unresolved = [r for r in eligible if r["gap_cp"] is None]
    take(quiet, lambda r: (abs(abs(r["gap_cp"])-65), r["ply"]), 2, "QUIET_30_100")
    take(large, lambda r: (-r["gap_cp"], r["ply"]), 3, "LARGE_ALTERNATIVE_GAP")
    take(unresolved, lambda r: r["ply"], 1, "NONFINITE_OR_BOUND")
    take(eligible, lambda r: (-abs(r["gap_cp"] or 0), r["ply"]), limit, "OTHER_CONTRAST")
    return sorted(chosen, key=lambda pair: pair[0]["ply"])


def build_card(b, row, reason, engine, provenance=None, *, profile="quick"):
    """One commentary card on a validated history-preserving candidate pair."""
    identity=ComparisonIdentity.from_board(b,row["played_uci"],row["rival_uci"])
    if row["fen_before"]!=identity.fen or row["ply"]!=len(identity.history)+1:
        raise ValueError("P18_CARD_ROW_SCOPE")
    report = generate(b, row["played_uci"], row["rival_uci"], engine, analysis_profile=profile)
    identity.check_engine_report(report)
    if provenance is not None:
        report["engine_provenance"] = provenance
    concepts = contrast(b, row["played_uci"], row["rival_uci"])
    facts = [{"label": DESCRIPTIONS[k], "a": format_concept_value(k, v["first"]),
              "b": format_concept_value(k, v["second"]), "limit": METRIC_LIMITS[k]}
             for k,v in concepts["concept_dimensions_different"].items()]
    branches = []
    for root in report["root_candidates"]:
        probe = root["opponent_reply_probe"]
        lines = []
        for reply in probe["reply_lines"]:
            trace = [root["move_uci"], reply["opponent_reply_uci"]]
            follow = reply["measured_own_contingent_followup_uci_or_null"]
            if follow is not None:
                trace.append(follow)
            lines.append({"frames": line_frames(b, trace)})
        pv = root["forced_root_evaluations"][str(report["forced_root_depths"][-1])]["pv_uci"]
        branches.append({"san": root["facts"]["san"], "pv": line_frames(b, pv),
                         "sampled": probe["sampled_reply_count"], "total": probe["opponent_replies_total"],
                         "replies": lines})
    deepest=str(report["forced_root_depths"][-1])
    cps=[exact_cp(r["forced_root_evaluations"][deepest]) for r in report["root_candidates"]]
    deepest_gap=None if any(x is None for x in cps) else cps[0]-cps[1]
    timeline = build_timeline(b, branches)
    story = narrative(b, branches, deepest_gap_cp=deepest_gap)
    identity.check_narrative(story)
    receipt=EvidenceReceipt(identity,"CANDIDATE_COMPARISON","finite engine search and replayed rule facts")
    hypotheses=HypothesisComposer().compose(b,*identity.pair)
    if hypotheses["receipt"]["identity"]!=identity.payload():
        raise ValueError("P19_HYPOTHESIS_SCOPE")
    names=[b.san(chess.Move.from_uci(u)) for u in identity.pair]
    for observation in hypotheses["observations"]:
        observation["text"]=summarize_text(observation,names)
        for witness in observation["witnesses"]:
            witness["frames"]=line_frames(b,witness["trace_uci"])
    builder=CounterfactualGraph()
    capture_graph=builder.build(b,*identity.pair,hypotheses=hypotheses,report=report)
    builder.verify(b,capture_graph,report=report)
    graph_md=graph_markdown(capture_graph,names,report)
    for edge in capture_graph["edges"]:
        edge["text"]=edge_text(edge,names)
        edge["conflict"]=conflict_text(edge,names,report)
        for branch in edge["branches"]:
            branch["frames"]=line_frames(b,branch["trace_uci"])
    relation_builder=RelationalContrast()
    relation_graph=relation_builder.build(b,*identity.pair)
    relation_builder.verify(b,relation_graph)
    legal_builder=LegalRelationResponses()
    legal_responses=legal_builder.build(b,*identity.pair,relation_graph=relation_graph,report=report)
    legal_builder.verify(b,legal_responses,relation_graph=relation_graph,report=report)
    return {"evidence_receipt":receipt.payload(),"candidate_hypotheses":hypotheses,"capture_graph":capture_graph,"relation_graph":relation_graph,"legal_relation_responses":legal_responses,"ply": row["ply"], "label": row["display_label"], "reason": reason,
                  "fen": row["fen_before"], "history_ply_count": len(b.move_stack),
                  "played_san": row["played_san"], "rival_san": row["rival_san"],
                  "profile": profile, "facts": facts, "branches": branches, "engine_report": report, "narrative": story, "strategy_timeline": timeline,
                  "markdown": timeline_markdown(timeline) + "\n\n" + narrative_markdown(story) + "\n\n" + make_markdown(report) + "\n\n" + markdown_append(concepts) + "\n\n" + hypothesis_markdown(hypotheses,names) + "\n\n" + graph_md + "\n\n" + relation_markdown(relation_graph,names) + "\n\n" + legal_response_markdown(legal_responses,names)}


def review_game(pgn, engine, provenance=None, *, max_cards=6):
    if type(max_cards) is not int or not 1 <= max_cards <= MAX_CARDS:
        raise ValueError("P8_BAD_CARD_LIMIT")
    imported = parse_pgn_text(pgn)
    board = chess.Board()
    rows = []
    calls = 0
    for pos in imported["positions"]:
        move = chess.Move.from_uci(pos["played_uci"])
        if (pos["fen_before"] != board.fen(en_passant="fen")
                or pos["history_uci"] != [m.uci() for m in board.move_stack]):
            raise ValueError("P8_HISTORY_DRIFT")
        row = {k: pos[k] for k in ("ply", "display_label", "played_uci", "played_san", "side_to_move", "fen_before")}
        row.update({"quiet": not (board.is_capture(move) or board.gives_check(move) or board.is_castling(move) or move.promotion),
                    "legal_move_count": board.legal_moves.count(), "gap_cp": None,
                    "white_played_cp": None, "white_rival_cp": None})
        if board.legal_moves.count() == 1:
            a = root_analysis(board, move, engine, SCAN_DEPTH)
            calls += 1
            ac = exact_cp(a)
            row.update({"status": "ONLY_LEGAL_MOVE", "played_search": a,
                        "white_played_cp": None if ac is None else (1 if board.turn else -1)*ac})
        else:
            scout = select_distinct_rival(board, move.uci(), engine)
            rival = chess.Move.from_uci(scout["rival"]["uci"])
            a = root_analysis(board, move, engine, SCAN_DEPTH)
            b = root_analysis(board, rival, engine, SCAN_DEPTH)
            calls += 3
            ac, bc = exact_cp(a), exact_cp(b)
            sign = 1 if board.turn else -1
            row.update({"status": "COMPARED", "rival_uci": rival.uci(), "rival_san": board.san(rival),
                        "scout": scout, "played_search": a, "rival_search": b,
                        "gap_cp": None if ac is None or bc is None else bc-ac,
                        "white_played_cp": None if ac is None else sign*ac,
                        "white_rival_cp": None if bc is None else sign*bc})
        rows.append(row)
        board.push(move)

    selected = choose_cards(rows, max_cards)
    cards = []
    for row, reason in selected:
        pos = imported["positions"][row["ply"]-1]
        b = chess.Board()
        for token in pos["history_uci"]:
            b.push_uci(token)
        cards.append(build_card(b, row, reason, engine, provenance))
    compared = sum(r["status"] == "COMPARED" for r in rows)
    quiet = sum(r["status"] == "COMPARED" and r["quiet"] and r["gap_cp"] is not None
                and 30 <= abs(r["gap_cp"]) <= 100 for r in rows)
    selected_quiet = sum(c["reason"] == "QUIET_30_100" for c in cards)
    summary = {"total_plies": len(rows), "compared": compared, "only_legal": len(rows)-compared,
               "finite_pairs": sum(r["gap_cp"] is not None for r in rows),
               "quiet_30_100_available": quiet, "quiet_30_100_reserved_selected": selected_quiet,
               "cards": len(cards), "scan_engine_calls": calls}
    md = ["# C3X — 대국 전체 복기", "",
          f"{len(rows)}개 반수 검사 · {compared}개 후보쌍 비교 · {len(cards)}개 상세 해설.", "",
          "깊이 8의 강제 후보쌍 비교와 깊이 9 대안 탐색으로 선별했다. 평가 그래프는 각 국면의 실제 수를 강제한 백 관점 평가이며, 승률이나 객관적 최선수 증명이 아니다.", "",
          "## 전체 수순", "", "| 수 | 대안 | 대안−실제 (두는 쪽 cp) |", "|---|---|---:|"]
    for r in rows:
        md.append(f"| {r['display_label']} | {r.get('rival_san','단일 합법 수')} | {r['gap_cp'] if r['gap_cp'] is not None else '미정'} |")
    for c in cards:
        md.extend(["", "## " + c["label"] + " 상세 복기", "", c["markdown"]])
    return {"schema": SCHEMA, "headers": imported["headers"], "summary": summary,
            "scan_depth": SCAN_DEPTH, "scout_depth": 9, "selection_is_outcome_informed": True,
            "all_plies_scanned": True, "all_legal_moves_scored": False,
            "human_utility_validated": False, "source_causality_proven": False,
            "engine_provenance": provenance, "timeline": rows, "cards": cards, "markdown": "\n".join(md)}
