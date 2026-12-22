"""Adaptive follow-up selection for the 16-world castling-rights search.

Consumes c3x_rights_factorial.collect output. It does not run an engine or
infer causes; it identifies one-right hypercube edges worth deeper probing.
"""
from statistics import fmean

RIGHTS = "KQkq"
SEARCH_SCHEMA = "c3x-rights-factorial-search-v1"
SUMMARY_SCHEMA = "c3x-rights-factorial-v1"
SCHEMA = "c3x-rights-edge-atlas-v1"


def _world(mask):
    return "".join(c for i, c in enumerate(RIGHTS) if mask & (1 << i)) or "-"


def _mask(world):
    if world == "-":
        return 0
    if not isinstance(world, str) or not world:
        raise ValueError("EDGE_ATLAS_BAD_WORLD")
    mask = 0
    for c in world:
        if c not in RIGHTS or mask & (1 << RIGHTS.index(c)):
            raise ValueError("EDGE_ATLAS_BAD_WORLD")
        mask |= 1 << RIGHTS.index(c)
    if _world(mask) != world:
        raise ValueError("EDGE_ATLAS_NONCANONICAL_WORLD")
    return mask


def _normalise(summary, candidates=None, depth=None):
    if not isinstance(summary, dict) or summary.get("schema") != SUMMARY_SCHEMA:
        raise ValueError("EDGE_ATLAS_BAD_SUMMARY_SCHEMA")
    pair, requested = summary.get("candidates"), summary.get("depth_requested")
    if (not isinstance(pair, list) or len(pair) != 2 or
            any(not isinstance(x, str) or not x for x in pair) or pair[0] == pair[1] or
            type(requested) is not int or requested < 1):
        raise ValueError("EDGE_ATLAS_BAD_SUMMARY_HEADER")
    if candidates is not None and pair != candidates:
        raise ValueError("EDGE_ATLAS_MIXED_CANDIDATES")
    if depth is not None and requested != depth:
        raise ValueError("EDGE_ATLAS_MIXED_DEPTH")
    root_multipv = summary.get("root_multipv", 1)
    if type(root_multipv) is not int or not 1 <= root_multipv <= 5:
        raise ValueError("EDGE_ATLAS_BAD_MULTIPV")
    cells = summary.get("cells")
    if not isinstance(cells, list) or len(cells) != 16:
        raise ValueError("EDGE_ATLAS_NEEDS_16_CELLS")

    by_mask, base_key, base_fen, forced_depths = {}, None, None, set()
    forced_complete_count = 0

    def check_fen(row, rights):
        nonlocal base_key, base_fen
        if row is None:
            return
        if not isinstance(row, dict):
            raise ValueError("EDGE_ATLAS_BAD_SEARCH_ROW")
        fen = row.get("fen")
        if fen is None:
            return
        if not isinstance(fen, str):
            raise ValueError("EDGE_ATLAS_BAD_FEN")
        fields = fen.split()
        if len(fields) != 6 or fields[2] != rights:
            raise ValueError("EDGE_ATLAS_FEN_WORLD_MISMATCH")
        key = tuple(fields[:2] + fields[3:])
        if base_key is None:
            base_key = key
            base_fen = " ".join(fields[:2] + ["-"] + fields[3:])
        elif key != base_key:
            raise ValueError("EDGE_ATLAS_MIXED_BASE_POSITION")

    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError("EDGE_ATLAS_BAD_CELL")
        mask = _mask(cell.get("rights"))
        if mask in by_mask:
            raise ValueError("EDGE_ATLAS_DUPLICATE_WORLD")
        gap, forced, unrestricted = cell.get("gap_cp"), cell.get("forced"), cell.get("unrestricted")
        if gap is not None and type(gap) is not int:
            raise ValueError("EDGE_ATLAS_BAD_GAP")
        if not isinstance(forced, list) or len(forced) != 2:
            raise ValueError("EDGE_ATLAS_BAD_FORCED_ROWS")
        if unrestricted is not None and not isinstance(unrestricted, dict):
            raise ValueError("EDGE_ATLAS_BAD_UNRESTRICTED_ROW")
        if unrestricted is not None:
            observed_multipv = unrestricted.get("multipv_requested", 1)
            if type(observed_multipv) is not int or observed_multipv != root_multipv:
                raise ValueError("EDGE_ATLAS_MIXED_MULTIPV")
        for index, row in enumerate(forced):
            if row is not None:
                if not isinstance(row, dict):
                    raise ValueError("EDGE_ATLAS_BAD_SEARCH_ROW")
                if row.get("kind") != "forced" or row.get("candidate") != pair[index] or row.get("score_pov") != "root_side_to_move":
                    raise ValueError("EDGE_ATLAS_BAD_FORCED_ORDER")
                if (row.get("depth_complete") is True and row.get("bound") == "none" and
                        row.get("mate") is None and type(row.get("cp")) is int and
                        type(row.get("depth")) is int and row["depth"] >= requested):
                    forced_depths.add(row["depth"])
                    forced_complete_count += 1
            check_fen(row, cell.get("rights"))
        check_fen(unrestricted, cell.get("rights"))
        by_mask[mask] = cell
    if set(by_mask) != set(range(16)):
        raise ValueError("EDGE_ATLAS_MISSING_WORLD")
    status = summary.get("status")
    if status == "COMPLETE_FINITE_GAPS":
        if len(forced_depths) != 1:
            raise ValueError("EDGE_ATLAS_BAD_FORCED_DEPTH")
        if forced_complete_count != 32 or any(cell.get("gap_cp") is None for cell in by_mask.values()):
            raise ValueError("EDGE_ATLAS_STATUS_GAP_MISMATCH")
        for cell in by_mask.values():
            first, second = cell["forced"]
            if first["depth"] != second["depth"] or cell["gap_cp"] != first["cp"] - second["cp"]:
                raise ValueError("EDGE_ATLAS_GAP_MISMATCH")
        if base_fen is None:
            raise ValueError("EDGE_ATLAS_MISSING_BASE_FEN")
    return {"candidates": list(pair), "depth": requested, "cells": by_mask,
            "status": status, "base_fen": base_fen, "root_multipv": root_multipv,
            "gaps_complete": status == "COMPLETE_FINITE_GAPS",
            "actual_depth": next(iter(forced_depths)) if len(forced_depths) == 1 else None}


def _top3(row, depth):
    if not isinstance(row, dict) or type(row.get("multipv_requested", 1)) is not int:
        return None
    requested = row.get("multipv_requested", 1)
    lines = row.get("multipv_lines")
    if requested < 3 or row.get("multipv_complete") is not True or not isinstance(lines, list) or len(lines) != requested:
        return None
    root_depth = row.get("depth")
    moves = []
    for rank, line in enumerate(lines, 1):
        if not isinstance(line, dict) or line.get("rank") != rank:
            return None
        move, actual = line.get("best_move"), line.get("depth")
        if (not isinstance(move, str) or not move or line.get("depth_complete") is not True or
                line.get("bound") != "none" or line.get("mate") is not None or
                type(line.get("cp")) is not int or type(actual) is not int or
                actual < depth or actual != root_depth):
            return None
        moves.append(move)
    if len(set(moves)) != len(moves) or moves[0] != row.get("best_move"):
        return None
    return moves[:3]


def _root(row, depth):
    if not isinstance(row, dict):
        return None
    move, actual = row.get("best_move"), row.get("depth")
    cp, mate = row.get("cp"), row.get("mate")
    if (row.get("kind") != "unrestricted" or row.get("candidate") is not None or
            row.get("scope") != "root" or row.get("score_pov") != "root_side_to_move" or
            row.get("depth_complete") is not True or row.get("bound") != "none" or
            not isinstance(move, str) or not move or type(actual) is not int or actual < depth or
            not ((type(cp) is int and mate is None) or (type(mate) is int and cp is None))):
        return None
    return {"best_move": move, "depth": actual, "cp": cp, "mate": mate,
            "multipv_requested": row.get("multipv_requested", 1),
            "top3_moves": _top3(row, depth)}


def _stable_bool(values, total):
    if len(values) < total:
        return "PARTIAL"
    if all(values):
        return "STABLE_TRUE"
    if not any(values):
        return "STABLE_FALSE"
    return "MIXED"


def _stable_sign(values, total):
    if len(values) < total:
        return "PARTIAL"
    signs = {1 if x > 0 else -1 if x < 0 else 0 for x in values}
    if len(signs) != 1:
        return "MIXED"
    return {1: "STABLE_POSITIVE", -1: "STABLE_NEGATIVE", 0: "STABLE_ZERO"}[next(iter(signs))]


def _shared_order(a, b):
    """Pair order on the intersection only; absent moves have no inferred rank."""
    if a is None or b is None:
        return None
    ia = {move: rank for rank, move in enumerate(a)}
    ib = {move: rank for rank, move in enumerate(b)}
    shared = sorted(ia.keys() & ib.keys())
    pairs = [{"pair": [x, y], "reversed": (ia[x] < ia[y]) != (ib[x] < ib[y])}
             for i, x in enumerate(shared) for y in shared[i + 1:]]
    return {"shared_count": len(shared), "pairs": pairs,
            "any_reversal": any(p["reversed"] for p in pairs) if pairs else None}


def _shared_order_summary(rows, total):
    """Require full repeated support before calling the same pair stable."""
    values = [r["top3_shared_order"] for r in rows if r["top3_shared_order"] is not None]
    by_pair = {}
    for value in values:
        for pair in value["pairs"]:
            by_pair.setdefault(tuple(pair["pair"]), []).append(pair["reversed"])
    return [{"pair": list(pair), "observed_repeats": len(flags),
             "reversal_count": sum(flags), "stability": _stable_bool(flags, total)}
            for pair, flags in sorted(by_pair.items())]


def _one_edge(item, mask, bit, right, repeat):
    a, b = item["cells"][mask], item["cells"][mask | bit]
    ga, gb = a.get("gap_cp"), b.get("gap_cp")
    delta = gb - ga if item["gaps_complete"] and type(ga) is int and type(gb) is int else None
    reversal = ga * gb < 0 if delta is not None else None
    ra, rb = _root(a.get("unrestricted"), item["depth"]), _root(b.get("unrestricted"), item["depth"])
    comparable = ra is not None and rb is not None and ra["depth"] == rb["depth"]
    root_delta = rb["cp"] - ra["cp"] if comparable and type(ra["cp"]) is int and type(rb["cp"]) is int else None
    top_a = ra["top3_moves"] if ra else None
    top_b = rb["top3_moves"] if rb else None
    top3_comparable = top_a is not None and top_b is not None and comparable
    membership_changed = set(top_a) != set(top_b) if top3_comparable else None
    order_changed = top_a != top_b if top3_comparable else None
    entered = [move for move in top_b if move not in top_a] if top3_comparable else None
    exited = [move for move in top_a if move not in top_b] if top3_comparable else None
    rank_changes = None
    if top3_comparable:
        rank_a = {move: rank for rank, move in enumerate(top_a, 1)}
        rank_b = {move: rank for rank, move in enumerate(top_b, 1)}
        rank_changes = [{"move": move, "rank_without": rank_a[move],
                         "rank_with": rank_b[move], "rank_delta": rank_b[move] - rank_a[move]}
                        for move in top_a if move in rank_b]
    return {
        "repeat": repeat, "right": right, "context_rights": _world(mask),
        "rights_without": _world(mask), "rights_with": _world(mask | bit),
        "root_move_without": ra["best_move"] if ra else None,
        "root_move_with": rb["best_move"] if rb else None,
        "root_switch": ra["best_move"] != rb["best_move"] if comparable else None,
        "root_score_without_cp": ra["cp"] if ra else None,
        "root_score_with_cp": rb["cp"] if rb else None,
        "root_score_delta_cp": root_delta,
        "top3_moves_without": top_a, "top3_moves_with": top_b,
        "top3_membership_changed": membership_changed,
        "top3_order_changed": order_changed,
        "top3_entered": entered, "top3_exited": exited,
        "top3_rank_changes": rank_changes,
        "top3_shared_order": _shared_order(top_a, top_b) if top3_comparable else None,
        "gap_without_cp": ga, "gap_with_cp": gb, "gap_delta_cp": delta,
        "gap_reversal": reversal,
    }

def _consensus(values, total):
    return values[0] if len(values) == total and len(set(values)) == 1 else None


def _aggregate_edge(rows, total):
    roots = [r["root_switch"] for r in rows if isinstance(r["root_switch"], bool)]
    reversals = [r["gap_reversal"] for r in rows if isinstance(r["gap_reversal"], bool)]
    deltas = [r["gap_delta_cp"] for r in rows if type(r["gap_delta_cp"]) is int]
    root_score_deltas = [r["root_score_delta_cp"] for r in rows if type(r["root_score_delta_cp"]) is int]
    top3_memberships = [r["top3_membership_changed"] for r in rows if isinstance(r["top3_membership_changed"], bool)]
    top3_orders = [r["top3_order_changed"] for r in rows if isinstance(r["top3_order_changed"], bool)]
    tms, tos = _stable_bool(top3_memberships, total), _stable_bool(top3_orders, total)
    shared_reversals = [r["top3_shared_order"]["any_reversal"] for r in rows
                        if r["top3_shared_order"] is not None and
                        isinstance(r["top3_shared_order"]["any_reversal"], bool)]
    if tms == "PARTIAL" or tos == "PARTIAL":
        top3_label = "TOP3_PARTIAL"
    elif tms == "MIXED" or tos == "MIXED":
        top3_label = "TOP3_MIXED"
    elif tms == tos == "STABLE_TRUE":
        top3_label = "TOP3_MEMBERSHIP_AND_ORDER"
    elif tms == "STABLE_TRUE":
        top3_label = "TOP3_MEMBERSHIP_ONLY"
    elif tos == "STABLE_TRUE":
        top3_label = "TOP3_ORDER_ONLY"
    else:
        top3_label = "TOP3_NEITHER"
    rs, gs, ds = _stable_bool(roots, total), _stable_bool(reversals, total), _stable_sign(deltas, total)
    if rs == gs == "STABLE_TRUE":
        label = "BOTH"
    elif rs == "STABLE_TRUE" and gs == "STABLE_FALSE":
        label = "ROOT_ONLY"
    elif rs == "STABLE_FALSE" and gs == "STABLE_TRUE":
        label = "GAP_ONLY"
    elif rs == gs == "STABLE_FALSE":
        label = "SENSITIVITY_ONLY" if any(x != 0 for x in deltas + root_score_deltas) else "NEITHER"
    elif rs == "MIXED" or gs == "MIXED" or ds == "MIXED":
        label = "MIXED"
    elif gs == "STABLE_TRUE":
        label = "GAP_REVERSAL_ROOT_HOLD"
    elif rs == "STABLE_TRUE":
        label = "ROOT_SWITCH_GAP_HOLD"
    elif any(x != 0 for x in deltas + root_score_deltas):
        label = "SENSITIVITY_WITH_PARTIAL_EVIDENCE"
    else:
        label = "PARTIAL"
    mean_delta = fmean(deltas) if deltas else None
    mean_root_delta = fmean(root_score_deltas) if root_score_deltas else None
    return {
        "right": rows[0]["right"], "context_rights": rows[0]["context_rights"],
        "rights_without": rows[0]["rights_without"], "rights_with": rows[0]["rights_with"],
        "root_move_without": _consensus([r["root_move_without"] for r in rows if r["root_move_without"]], total),
        "root_move_with": _consensus([r["root_move_with"] for r in rows if r["root_move_with"]], total),
        "root_switch_stability": rs, "root_switch_count": sum(roots),
        "root_comparable_repeats": len(roots),
        "root_score_delta_mean_cp": round(mean_root_delta, 6) if mean_root_delta is not None else None,
        "root_score_delta_range_cp": [min(root_score_deltas), max(root_score_deltas)] if root_score_deltas else None,
        "root_score_comparable_repeats": len(root_score_deltas),
        "gap_reversal_stability": gs, "gap_reversal_count": sum(reversals),
        "gap_comparable_repeats": len(reversals),
        "gap_delta_mean_cp": round(mean_delta, 6) if mean_delta is not None else None,
        "gap_delta_range_cp": [min(deltas), max(deltas)] if deltas else None,
        "gap_delta_comparable_repeats": len(deltas), "gap_delta_sign_stability": ds,
        "top3_membership_stability": tms, "top3_order_stability": tos,
        "top3_membership_change_count": sum(top3_memberships),
        "top3_order_change_count": sum(top3_orders),
        "top3_comparable_repeats": len(top3_memberships),
        "top3_classification": top3_label,
        "top3_shared_order_stability": _stable_bool(shared_reversals, total),
        "top3_shared_order_comparable_repeats": len(shared_reversals),
        "top3_shared_pair_evidence": _shared_order_summary(rows, total),
        "top3_entered_consensus": (list(_consensus([tuple(r["top3_entered"]) for r in rows if isinstance(r["top3_entered"], list)], total))
                                   if _consensus([tuple(r["top3_entered"]) for r in rows if isinstance(r["top3_entered"], list)], total) is not None else None),
        "top3_exited_consensus": (list(_consensus([tuple(r["top3_exited"]) for r in rows if isinstance(r["top3_exited"], list)], total))
                                  if _consensus([tuple(r["top3_exited"]) for r in rows if isinstance(r["top3_exited"], list)], total) is not None else None),
        "classification": label, "repeat_evidence": rows,
    }


def _endpoint(items):
    ga, gb, deltas, reversals, roots, moves_a, moves_b, root_deltas, evidence = [], [], [], [], [], [], [], [], []
    for item in items:
        a, b = item["cells"][0], item["cells"][15]
        x, y = a.get("gap_cp"), b.get("gap_cp")
        if item["gaps_complete"] and type(x) is int and type(y) is int:
            ga.append(x); gb.append(y); deltas.append(y - x); reversals.append(x * y < 0)
        ra, rb = _root(a.get("unrestricted"), item["depth"]), _root(b.get("unrestricted"), item["depth"])
        switch = ra["best_move"] != rb["best_move"] if ra and rb and ra["depth"] == rb["depth"] else None
        root_delta = rb["cp"] - ra["cp"] if ra and rb and ra["depth"] == rb["depth"] and type(ra["cp"]) is int and type(rb["cp"]) is int else None
        if switch is not None:
            roots.append(switch); moves_a.append(ra["best_move"]); moves_b.append(rb["best_move"])
        if root_delta is not None:
            root_deltas.append(root_delta)
        evidence.append({"gap_without_cp": x, "gap_all_cp": y,
                         "root_move_without": ra["best_move"] if ra else None,
                         "root_move_all": rb["best_move"] if rb else None,
                         "root_score_without_cp": ra["cp"] if ra else None,
                         "root_score_all_cp": rb["cp"] if rb else None,
                         "root_score_delta_cp": root_delta, "root_switch": switch})
    n = len(items)
    return {
        "rights_a": "-", "rights_b": "KQkq",
        "root_move_without": _consensus(moves_a, n), "root_move_all": _consensus(moves_b, n),
        "root_switch_stability": _stable_bool(roots, n), "root_comparable_repeats": len(roots),
        "root_score_delta_mean_cp": round(fmean(root_deltas), 6) if root_deltas else None,
        "root_score_delta_range_cp": [min(root_deltas), max(root_deltas)] if root_deltas else None,
        "root_score_comparable_repeats": len(root_deltas),
        "gap_reversal_stability": _stable_bool(reversals, n), "gap_reversal_comparable_repeats": len(reversals),
        "gap_without_mean_cp": round(fmean(ga), 6) if ga else None,
        "gap_all_mean_cp": round(fmean(gb), 6) if gb else None,
        "gap_delta_mean_cp": round(fmean(deltas), 6) if deltas else None,
        "gap_delta_comparable_repeats": len(deltas), "repeat_evidence": evidence,
    }


def _priority(edge):
    ranks = {"BOTH": 6, "ROOT_ONLY": 5, "GAP_ONLY": 4,
             "GAP_REVERSAL_ROOT_HOLD": 3, "ROOT_SWITCH_GAP_HOLD": 3,
             "MIXED": 2, "SENSITIVITY_ONLY": 1,
             "SENSITIVITY_WITH_PARTIAL_EVIDENCE": 1, "PARTIAL": 0, "NEITHER": -1}
    deltas = [edge.get("gap_delta_mean_cp"), edge.get("root_score_delta_mean_cp")]
    magnitude = max((abs(x) for x in deltas if type(x) in (int, float)), default=-1)
    top3_ranks = {"TOP3_MEMBERSHIP_AND_ORDER": 5, "TOP3_MEMBERSHIP_ONLY": 4,
                  "TOP3_ORDER_ONLY": 3, "TOP3_MIXED": 2, "TOP3_PARTIAL": 0,
                  "TOP3_NEITHER": -1}
    return max(ranks[edge["classification"]], top3_ranks[edge["top3_classification"]]), magnitude


def _reason(label):
    return {
        "BOTH": "Adding this right stably changes the unrestricted best move and reverses the forced candidate gap.",
        "ROOT_ONLY": "The unrestricted best move changes, but the forced candidate gap does not reverse; inspect third-move competition and search paths.",
        "GAP_ONLY": "The forced candidate gap reverses while the unrestricted best move stays fixed; inspect whether another move remains dominant.",
        "GAP_REVERSAL_ROOT_HOLD": "The forced candidate gap reverses, but unrestricted root-choice evidence is incomplete.",
        "ROOT_SWITCH_GAP_HOLD": "The unrestricted best move changes, but forced-gap evidence is incomplete.",
        "MIXED": "Repeats disagree; investigate search stability before drawing a strategic conclusion.",
        "SENSITIVITY_ONLY": "A searched root score or forced candidate gap changes without a move switch or sign reversal.",
        "SENSITIVITY_WITH_PARTIAL_EVIDENCE": "A score changes, but one or more comparison channels are incomplete.",
    }.get(label, "Partial evidence; do not infer a stable effect.")


def _edge_reason(edge):
    if edge["classification"] in ("NEITHER", "PARTIAL", "SENSITIVITY_ONLY") and edge["top3_classification"] in (
            "TOP3_MEMBERSHIP_AND_ORDER", "TOP3_MEMBERSHIP_ONLY", "TOP3_ORDER_ONLY", "TOP3_MIXED"):
        return "The root top-three membership or order changes even though the existing best-move/forced-gap channels do not fully describe it; inspect the complete PVs."
    return _reason(edge["classification"])


def build_followup_plan(result, *, max_followups=4):
    """Build a bounded paired-probe plan from one to three factorial repeats."""
    if type(max_followups) is not int or not 1 <= max_followups <= 8:
        raise ValueError("EDGE_ATLAS_BAD_FOLLOWUP_LIMIT")
    if not isinstance(result, dict) or result.get("schema") != SEARCH_SCHEMA:
        raise ValueError("EDGE_ATLAS_BAD_SEARCH_SCHEMA")
    summaries = result.get("summaries")
    if not isinstance(summaries, list) or not 1 <= len(summaries) <= 3:
        raise ValueError("EDGE_ATLAS_BAD_REPEAT_COUNT")

    items, candidates, depth, base_fen, root_multipv = [], None, None, None, None
    for summary in summaries:
        item = _normalise(summary, candidates, depth)
        if root_multipv is None:
            root_multipv = item["root_multipv"]
        elif item["root_multipv"] != root_multipv:
            raise ValueError("EDGE_ATLAS_MIXED_MULTIPV")
        candidates = item["candidates"] if candidates is None else candidates
        depth = item["depth"] if depth is None else depth
        if item["base_fen"] is not None:
            if base_fen is not None and base_fen != item["base_fen"]:
                raise ValueError("EDGE_ATLAS_MIXED_REPEAT_POSITION")
            base_fen = item["base_fen"]
        items.append(item)

    groups = {}
    for bit, right in enumerate(RIGHTS):
        for mask in range(16):
            if not mask & (1 << bit):
                groups[(right, mask)] = [_one_edge(item, mask, 1 << bit, right, i)
                                         for i, item in enumerate(items, 1)]
    edges = [_aggregate_edge(rows, len(items)) for rows in groups.values()]
    edges.sort(key=lambda e: (RIGHTS.index(e["right"]), _mask(e["rights_without"])))

    per_right = {}
    for right in RIGHTS:
        subset = [e for e in edges if e["right"] == right]
        deltas = [r["gap_delta_cp"] for e in subset for r in e["repeat_evidence"]
                  if type(r["gap_delta_cp"]) is int]
        root_deltas = [r["root_score_delta_cp"] for e in subset for r in e["repeat_evidence"]
                       if type(r["root_score_delta_cp"]) is int]
        signs = {1 if x > 0 else -1 if x < 0 else 0 for x in deltas}
        root_signs = {1 if x > 0 else -1 if x < 0 else 0 for x in root_deltas}
        per_right[right] = {
            "edge_count": 8,
            "root_switch_edge_count": sum(e["root_switch_stability"] == "STABLE_TRUE" for e in subset),
            "root_comparable_edge_count": sum(e["root_comparable_repeats"] == len(items) for e in subset),
            "gap_reversal_edge_count": sum(e["gap_reversal_stability"] == "STABLE_TRUE" for e in subset),
            "gap_comparable_edge_count": sum(e["gap_comparable_repeats"] == len(items) for e in subset),
            "top3_membership_change_edge_count": sum(e["top3_membership_stability"] == "STABLE_TRUE" for e in subset),
            "top3_order_change_edge_count": sum(e["top3_order_stability"] == "STABLE_TRUE" for e in subset),
            "top3_comparable_edge_count": sum(e["top3_comparable_repeats"] == len(items) for e in subset),
            "gap_delta_comparable_observations": len(deltas),
            "mean_gap_delta_cp": round(fmean(deltas), 6) if deltas else None,
            "gap_delta_range_cp": [min(deltas), max(deltas)] if deltas else None,
            "mean_root_score_delta_cp": round(fmean(root_deltas), 6) if root_deltas else None,
            "root_score_delta_range_cp": [min(root_deltas), max(root_deltas)] if root_deltas else None,
            "root_score_comparable_observations": len(root_deltas),
            "root_score_delta_sign_pattern": ("MIXED" if len(root_signs) > 1 else "POSITIVE" if root_signs == {1}
                                               else "NEGATIVE" if root_signs == {-1} else "ZERO" if root_signs == {0} else "NO_DATA"),
            "gap_delta_sign_pattern": ("MIXED" if len(signs) > 1 else "POSITIVE" if signs == {1}
                                        else "NEGATIVE" if signs == {-1} else "ZERO" if signs == {0} else "NO_DATA"),
        }

    endpoint = _endpoint(items)
    informative = [e for e in edges if e["classification"] not in ("NEITHER", "PARTIAL") or
                   e["top3_classification"] in ("TOP3_MEMBERSHIP_AND_ORDER", "TOP3_MEMBERSHIP_ONLY",
                                                "TOP3_ORDER_ONLY", "TOP3_MIXED")]
    selected = []
    for right in RIGHTS:
        options = [e for e in informative if e["right"] == right]
        if options:
            selected.append(max(options, key=_priority))
    selected.sort(key=_priority, reverse=True)
    if len(selected) > max_followups:
        selected = selected[:max_followups]
    if len(selected) < max_followups:
        used = {(e["right"], e["rights_without"]) for e in selected}
        rest = [e for e in informative if (e["right"], e["rights_without"]) not in used]
        rest.sort(key=_priority, reverse=True)
        selected.extend(rest[:max_followups - len(selected)])

    pairs = [{"pair_id": f"R{i}-{e['right']}-{e['rights_without']}-to-{e['rights_with']}",
              "kind": "SINGLE_RIGHT_EDGE", "right_toggled": e["right"],
              "rights_a": e["rights_without"], "rights_b": e["rights_with"],
              "context_rights": e["context_rights"], "classification": e["classification"],
              "gap_delta_mean_cp": e["gap_delta_mean_cp"],
              "root_score_delta_mean_cp": e["root_score_delta_mean_cp"],
              "root_switch_stability": e["root_switch_stability"],
              "gap_reversal_stability": e["gap_reversal_stability"],
              "top3_classification": e["top3_classification"],
              "top3_membership_stability": e["top3_membership_stability"],
              "top3_order_stability": e["top3_order_stability"],
              "top3_shared_order_stability": e["top3_shared_order_stability"],
              "top3_shared_pair_evidence": e["top3_shared_pair_evidence"],
              "top3_entered": e["top3_entered_consensus"],
              "top3_exited": e["top3_exited_consensus"],
              "priority_reason": _edge_reason(e)}
             for i, e in enumerate(selected, 1)]

    gaps_complete = all(item["gaps_complete"] for item in items)
    actual_depths = {item["actual_depth"] for item in items if item["actual_depth"] is not None}
    if len(actual_depths) > 1:
        raise ValueError("EDGE_ATLAS_MIXED_ACTUAL_DEPTH")
    actual_depth = next(iter(actual_depths)) if len(actual_depths) == 1 else None
    roots_complete = True
    for item in items:
        roots = [_root(cell.get("unrestricted"), item["depth"]) for cell in item["cells"].values()]
        if (any(row is None for row in roots) or len({row["depth"] for row in roots}) != 1 or
                (item["actual_depth"] is not None and {row["depth"] for row in roots if row is not None} != {item["actual_depth"]}) or
                (item["root_multipv"] >= 3 and any(row["top3_moves"] is None for row in roots if row is not None))):
            roots_complete = False
            break
    return {
        "schema": SCHEMA,
        "status": "READY" if gaps_complete and roots_complete else "PARTIAL_ROOT" if gaps_complete else "PARTIAL",
        "candidate_pair": candidates, "root_multipv": root_multipv,
        "candidate_gap_definition": f"{candidates[0]} minus {candidates[1]}, root side-to-move centipawns",
        "depth_requested": depth, "actual_search_depth": actual_depth, "repeat_count": len(items),
        "base_fen_no_castling_rights": base_fen,
        "endpoint_pair": endpoint, "per_right": per_right,
        "hypercube_edge_count": len(edges), "edges": edges,
        "classification_legend": {
            "BOTH": "unrestricted best-move switch + forced-gap sign reversal",
            "ROOT_ONLY": "unrestricted best-move switch without forced-gap sign reversal",
            "GAP_ONLY": "forced-gap sign reversal without unrestricted best-move switch",
            "GAP_REVERSAL_ROOT_HOLD": "forced-gap reversal with incomplete root-choice evidence",
            "ROOT_SWITCH_GAP_HOLD": "root-choice switch with incomplete forced-gap evidence",
            "SENSITIVITY_ONLY": "root score or forced gap changes without either switch",
            "SENSITIVITY_WITH_PARTIAL_EVIDENCE": "score sensitivity with incomplete comparison channels",
            "MIXED": "repeat-level evidence disagrees",
            "PARTIAL": "insufficient comparable evidence",
            "NEITHER": "no change observed on this edge",
        },
        "followup_plan": {
            "selection_policy": "endpoint contrast plus one informative edge per right, including available top-three ranking changes, then highest-priority remaining contexts",
            "max_single_right_pairs": max_followups,
            "selection_authority": "SINGLE_DEPTH_UNGATED; spend deep searches only on gate_depth_ladder edges",
            "endpoint_pair_for_deeper_strategy": {"rights_a": "-", "rights_b": "KQkq"},
            "selected_pairs": pairs,
            "next_use": "Run each selected rights_a/rights_b pair through the existing two-world driver with the same FEN and continuation probes; preserve root MultiPV width across worlds and inspect the complete top-three PVs. The top three are an engine-ranked shortlist, not the full legal-move set.",
        },
        "interpretation_limits": [
            "Finite-depth search-observation selection, not causal attribution.",
            "Unrestricted best-move switches, unrestricted root-score changes, and forced candidate-gap reversals are separate outcomes.",
            "The unrestricted root score is a searched position score, not a static evaluation.",
            "Root top-three ranking comparisons require root_multipv >= 3 and complete PVs at the same depth; MultiPV=1 remains the default.",
            "Top-three order change means list inequality, not necessarily a relative preference reversal. Shared-order evidence compares only jointly observed candidate pairs; absence implies no rank or legality.",
            "MultiPV width changes search allocation; compare searched root scores only within the same width and configuration.",
            "MultiPV top-three is an engine-ranked shortlist, not the full legal-move set or a complete strategy tree.",
            "Forced candidate gaps use separate single-PV searches and remain distinct from unrestricted MultiPV root ranking.",
            "A forced candidate gap does not establish unrestricted root ranking; a third move may dominate.",
            "Equal requested depth does not imply equal nodes, time, or search effort.",
            "The sixteen rights combinations are synthetic FEN worlds; validity is not proof of game reachability.",
            "Selected pairs are follow-up suggestions only; this function performs no engine search.",
        ],
    }


LADDER_SCHEMA = "c3x-rights-edge-ladder-v1"


def _band(cells, depth, candidates):
    """Largest |unrestricted - forced| CP for one move in one world: search noise.

    Nothing about the position differs between the two searches, so a gap no
    larger than this cannot be told from search-path variation.
    """
    noise = []
    for cell in cells.values():
        root = _root(cell.get("unrestricted"), depth)
        for candidate, row in zip(candidates, cell["forced"]):
            if (root and row and root["best_move"] == candidate and row["depth"] == root["depth"]
                    and type(root["cp"]) is int and type(row["cp"]) is int and row["bound"] == "none"):
                noise.append(abs(root["cp"] - row["cp"]))
    return {"band_cp": max(noise) if len(noise) >= 8 else None, "worlds_measured": len(noise)}


def gate_depth_ladder(results):
    """Keep only edges whose forced-gap evidence survives depth and noise.

    results: factorial searches of the same root, pair and width at three or
    more consecutive depths. Repeats at one depth only confirm determinism with
    one thread; stability here means agreement across depths. An edge is a
    RESOLVED_REVERSAL when both forced gaps exceed the band with opposite signs,
    or a RESOLVED_SHIFT when the change of gap does, with the same sign at every
    depth. Root best-move switches never qualify alone: MultiPV width moves them.
    """
    if not isinstance(results, list) or len(results) < 3:
        raise ValueError("EDGE_LADDER_NEEDS_3_DEPTHS")
    items = []
    for result in results:
        if not isinstance(result, dict) or result.get("schema") != SEARCH_SCHEMA or not result.get("summaries"):
            raise ValueError("EDGE_ATLAS_BAD_SEARCH_SCHEMA")
        items.append(_normalise(result["summaries"][0]))
    items.sort(key=lambda item: item["depth"])
    depths = [item["depth"] for item in items]
    if depths != list(range(depths[0], depths[0] + len(depths))):
        raise ValueError("EDGE_LADDER_DEPTHS_NOT_CONSECUTIVE")
    if any(item[key] != items[0][key] for item in items for key in ("candidates", "root_multipv")) or \
            len({item["base_fen"] for item in items if item["base_fen"]}) != 1:
        raise ValueError("EDGE_LADDER_MIXED_INPUT")
    bands = [_band(item["cells"], item["depth"], item["candidates"]) for item in items]
    complete = all(item["gaps_complete"] and item["actual_depth"] == item["depth"] for item in items)
    measured = all(band["band_cp"] is not None for band in bands)
    edges = []
    for bit, right in enumerate(RIGHTS):
        for mask in range(16):
            if mask & (1 << bit):
                continue
            pairs = [(item["cells"][mask].get("gap_cp"), item["cells"][mask | 1 << bit].get("gap_cp")) for item in items]
            label = "HOLD"
            if complete and measured:
                beyond = lambda values: (all(abs(v) > band["band_cp"] for v, band in zip(values, bands))
                                         and len({v > 0 for v in values}) == 1)
                without, with_right = zip(*pairs)
                if beyond(without) and beyond(with_right) and without[0] * with_right[0] < 0:
                    label = "RESOLVED_REVERSAL"
                elif beyond([b - a for a, b in pairs]):
                    label = "RESOLVED_SHIFT"
                else:
                    label = "UNRESOLVED"
            edges.append({"right": right, "rights_without": _world(mask), "rights_with": _world(mask | 1 << bit),
                          "gaps_cp": [list(pair) for pair in pairs], "evidence": label})
    kept = sorted((e for e in edges if e["evidence"].startswith("RESOLVED")),
                  key=lambda e: (e["evidence"] != "RESOLVED_REVERSAL", -min(abs(b - a) for a, b in e["gaps_cp"])))
    return {"schema": LADDER_SCHEMA, "candidate_pair": items[0]["candidates"], "root_multipv": items[0]["root_multipv"],
            "depths": depths, "noise": bands, "edges": edges, "selected_edges": kept,
            "status": "HOLD_INCOMPLETE" if not complete else "HOLD_BAND_UNMEASURED" if not measured
            else "READY" if kept else "NO_RESOLVED_EDGE",
            "scope": "Selection gate for deeper probes at these depths; not a causal claim and not an estimate of population noise."}
