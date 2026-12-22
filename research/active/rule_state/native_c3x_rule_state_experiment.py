"""Matched Stockfish search matrix for castling-rights counterfactuals.

Runs unrestricted root searches and isolated forced-candidate searches in two
FEN worlds that differ only in castling rights. Each search gets a fresh UCI
game token (ucinewgame/hash reset). No search runs at import time.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

# Direct script invocation uses the shared product modules.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "product"))
from c3x_state_contrast import world_fens

UCI = re.compile(r"[a-h][1-8][a-h][1-8][qrbn]?\Z")
MAX_INPUT = 1024 * 1024


def require(ok, label):
    if not ok:
        raise ValueError(label)


def _validate(data):
    required = {"fen", "rights_a", "rights_b", "candidates"}
    allowed = required | {"depth", "repeats", "continuation_probes"}
    require(isinstance(data, dict) and required <= set(data) and not set(data) - allowed,
            "RULE_STATE_FIELDS")
    require(isinstance(data["fen"], str) and 0 < len(data["fen"]) <= 512, "RULE_STATE_FEN")
    fens = world_fens(data["fen"], data["rights_a"], data["rights_b"])
    candidates = data["candidates"]
    require(isinstance(candidates, list) and len(candidates) == 2
            and all(isinstance(x, str) and UCI.fullmatch(x) for x in candidates)
            and len(set(candidates)) == 2, "RULE_STATE_CANDIDATES")
    depth = data.get("depth", 75)
    repeats = data.get("repeats", 1)
    require(type(depth) is int and 1 <= depth <= 128, "RULE_STATE_DEPTH")
    require(type(repeats) is int and 1 <= repeats <= 3, "RULE_STATE_REPEATS")
    probes = data.get("continuation_probes", [])
    require(isinstance(probes, list) and len(probes) <= 8, "RULE_STATE_PROBES")
    ids = set()
    normalized = []
    for p in probes:
        require(isinstance(p, dict) and set(p) <= {"id", "line", "candidates", "depth", "strategy_tree"}
                and {"id", "line", "candidates"} <= set(p), "RULE_STATE_PROBE_FIELDS")
        ident = p["id"]
        require(isinstance(ident, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", ident)
                and ident not in ids, "RULE_STATE_PROBE_ID")
        ids.add(ident)
        line = p["line"]
        moves = p["candidates"]
        pd = p.get("depth", min(depth, 40))
        require(isinstance(line, list) and 1 <= len(line) <= 64
                and all(isinstance(x, str) and UCI.fullmatch(x) for x in line),
                "RULE_STATE_PROBE_LINE")
        require(isinstance(moves, list) and 2 <= len(moves) <= 4
                and all(isinstance(x, str) and UCI.fullmatch(x) for x in moves)
                and len(set(moves)) == len(moves), "RULE_STATE_PROBE_CANDIDATES")
        require(type(pd) is int and 1 <= pd <= 128, "RULE_STATE_PROBE_DEPTH")
        tree = p.get("strategy_tree")
        tree_normalized = None
        if tree is not None:
            require(isinstance(tree, dict) and set(tree) == {"candidates", "k", "depth"},
                    "RULE_STATE_STRATEGY_TREE_FIELDS")
            tc = tree["candidates"]
            require(isinstance(tc, list) and len(tc) == 2
                    and all(isinstance(x, str) and UCI.fullmatch(x) for x in tc)
                    and len(set(tc)) == 2 and all(x in moves for x in tc),
                    "RULE_STATE_STRATEGY_TREE_CANDIDATES")
            tk, td = tree["k"], tree["depth"]
            require(type(tk) is int and 1 <= tk <= 3, "RULE_STATE_STRATEGY_TREE_K")
            require(type(td) is int and 4 <= td <= 12, "RULE_STATE_STRATEGY_TREE_DEPTH")
            tree_normalized = {"candidates": list(tc), "k": tk, "depth": td}
        normalized.append({"id": ident, "line": list(line), "candidates": list(moves),
                           "depth": pd, "strategy_tree": tree_normalized})
    return fens, list(candidates), depth, repeats, normalized


def _board(factory, fen, expected_rights):
    b = factory(fen)
    require(b.is_valid(), "RULE_STATE_INVALID_BOARD")
    require(b.castling_xfen() == expected_rights, "RULE_STATE_RIGHTS_NORMALIZED")
    require(not b.is_game_over(claim_draw=False), "RULE_STATE_TERMINAL_ROOT")
    return b


def _score_line(board, info, *, world, repeat, kind, candidate, depth, scope):
    require(isinstance(info, dict) and info.get("score") is not None, "RULE_STATE_MISSING_SCORE")
    pv = info.get("pv")
    require(isinstance(pv, list) and 1 <= len(pv) <= 256, "RULE_STATE_MISSING_PV")
    require(candidate is None or pv[0].uci() == candidate, "RULE_STATE_FORCED_ROOT_MISMATCH")
    pov = info["score"].pov(board.turn)
    cp, mate = pov.score(), pov.mate()
    require(cp is None or type(cp) is int, "RULE_STATE_BAD_CP")
    require(mate is None or type(mate) is int, "RULE_STATE_BAD_MATE")
    lower, upper = bool(info.get("lowerbound")), bool(info.get("upperbound"))
    if info["score"].turn != board.turn:
        lower, upper = upper, lower
    bound = "both" if lower and upper else "lower" if lower else "upper" if upper else "none"
    replay = board.copy(stack=True)
    pv_uci, pv_san = [], []
    for move in pv:
        require(move in replay.legal_moves, "RULE_STATE_ILLEGAL_ENGINE_PV")
        pv_uci.append(move.uci())
        pv_san.append(replay.san(move))
        replay.push(move)
    actual_depth = info.get("depth")
    require(actual_depth is None or type(actual_depth) is int, "RULE_STATE_BAD_DEPTH")
    elapsed = info.get("time")
    require(elapsed is None or (isinstance(elapsed, (int, float)) and math.isfinite(elapsed)),
            "RULE_STATE_BAD_TIME")
    return {
        "scope": scope, "world": world, "repeat": repeat, "kind": kind,
        "candidate": candidate, "fen": board.fen(en_passant="fen"),
        "side_to_move": "white" if board.turn else "black",
        "score_pov": "root_side_to_move", "depth_requested": depth,
        "depth": actual_depth, "depth_complete": type(actual_depth) is int and actual_depth >= depth,
        "seldepth": info.get("seldepth"), "cp": cp, "mate": mate, "bound": bound,
        "nodes": info.get("nodes"), "nps": info.get("nps"), "time_seconds": elapsed,
        "hashfull": info.get("hashfull"), "tbhits": info.get("tbhits"),
        "best_move": pv_uci[0], "pv": pv_uci, "pv_san": pv_san,
    }


def _score_record(board, info, *, world, repeat, kind, candidate, depth, scope, multipv=1):
    require(type(multipv) is int and 1 <= multipv <= 5, "RULE_STATE_MULTIPV")
    require(candidate is None or multipv == 1, "RULE_STATE_FORCED_MULTIPV")
    infos = info if isinstance(info, list) else [info]
    require(1 <= len(infos) <= multipv, "RULE_STATE_UNEXPECTED_MULTIPV")
    lines = []
    for rank, item in enumerate(infos, 1):
        if isinstance(item, dict) and item.get("multipv") is not None:
            require(type(item["multipv"]) is int and item["multipv"] == rank,
                    "RULE_STATE_MULTIPV_ORDER")
        lines.append(_score_line(board, item, world=world, repeat=repeat, kind=kind,
                                 candidate=candidate, depth=depth, scope=scope))
    record = lines[0]
    if multipv > 1:
        record["multipv_requested"] = multipv
        record["multipv_lines"] = [
            {"rank": rank, **{key: line[key] for key in (
                "best_move", "depth", "depth_complete", "cp", "mate", "bound",
                "nodes", "pv", "pv_san")}}
            for rank, line in enumerate(lines, 1)
        ]
        actual_depths = {line["depth"] for line in lines if type(line["depth"]) is int}
        record["multipv_complete"] = (
            len(lines) == multipv and len(actual_depths) == 1 and
            all(line["depth_complete"] and line["bound"] == "none"
                and line["mate"] is None and type(line["cp"]) is int for line in lines) and
            len({line["best_move"] for line in lines}) == len(lines)
        )
    return record

def _run_one(engine, board, limit_factory, info_all, *, world, repeat, kind,
             candidate, depth, scope, multipv=1):
    require(type(multipv) is int and 1 <= multipv <= 5, "RULE_STATE_MULTIPV")
    require(candidate is None or multipv == 1, "RULE_STATE_FORCED_MULTIPV")
    root = None if candidate is None else board.parse_uci(candidate)
    kwargs = {"root_moves": None if root is None else [root],
              "game": object(), "info": info_all}
    if multipv > 1:
        kwargs["multipv"] = multipv
    info = engine.analyse(board.copy(stack=True), limit_factory(depth), **kwargs)
    return _score_record(board, info, world=world, repeat=repeat, kind=kind,
                         candidate=candidate, depth=depth, scope=scope, multipv=multipv)


def _exact(row):
    return (row["depth_complete"] and row["bound"] == "none"
            and row["mate"] is None and type(row["cp"]) is int)


def _summary(records, candidates, repeats):
    per_repeat = []
    for repeat in range(1, repeats + 1):
        worlds = {}
        for world in ("A", "B"):
            rows = [r for r in records if r["repeat"] == repeat and r["world"] == world]
            unrestricted = next((r for r in rows if r["kind"] == "unrestricted"), None)
            forced = {r["candidate"]: r for r in rows if r["kind"] == "forced"}
            worlds[world] = {
                "unrestricted": None if unrestricted is None else {
                    "best_move": unrestricted["best_move"], "depth": unrestricted["depth"],
                    "depth_complete": unrestricted["depth_complete"], "bound": unrestricted["bound"],
                    "multipv_requested": unrestricted.get("multipv_requested", 1),
                    "multipv_complete": unrestricted.get("multipv_complete", False),
                    "multipv_lines": unrestricted.get("multipv_lines", [])},
                "forced_scores_cp": {c: (forced[c]["cp"] if c in forced and _exact(forced[c]) else None)
                                     for c in candidates},
            }
        pairs = []
        for i, a in enumerate(candidates):
            for b in candidates[i + 1:]:
                rows_by_world = {}
                for world in ("A", "B"):
                    rows_by_world[world] = {r["candidate"]: r for r in records
                        if r["repeat"] == repeat and r["world"] == world
                        and r["kind"] == "forced" and r["candidate"] in (a, b)}
                four = [rows_by_world[w].get(c) for w in ("A", "B") for c in (a, b)]
                same_depth = all(x is not None and _exact(x) for x in four) and len({x["depth"] for x in four}) == 1
                ga = worlds["A"]["forced_scores_cp"][a]
                gb = worlds["A"]["forced_scores_cp"][b]
                ha = worlds["B"]["forced_scores_cp"][a]
                hb = worlds["B"]["forced_scores_cp"][b]
                gap_a = None if not same_depth else ga - gb
                gap_b = None if not same_depth else ha - hb
                pairs.append({
                    "candidate_a": a, "candidate_b": b,
                    "gap_A_cp": gap_a, "gap_B_cp": gap_b,
                    "strict_preference_reversal": None if gap_a is None or gap_b is None
                        else gap_a * gap_b < 0,
                    "difference_of_differences_cp": None if gap_a is None or gap_b is None
                        else gap_a - gap_b,
                })
        ua, ub = worlds["A"]["unrestricted"], worlds["B"]["unrestricted"]
        complete = (ua is not None and ub is not None and ua["depth_complete"] and ub["depth_complete"]
                    and ua["bound"] == "none" and ub["bound"] == "none")
        best_a = None if ua is None else ua["best_move"]
        best_b = None if ub is None else ub["best_move"]
        per_repeat.append({
            "repeat": repeat, "worlds": worlds, "pairwise_forced_gaps": pairs,
            "unrestricted_best_move_switch": None if not complete else best_a != best_b,
            "unrestricted_best_moves_are_distinct_candidates": None if not complete
                else best_a in candidates and best_b in candidates and best_a != best_b,
            "unrestricted_best_moves_follow_candidate_order": None if not complete
                else best_a == candidates[0] and best_b == candidates[1],
        })
    reversal_states = [p["strict_preference_reversal"]
                       for r in per_repeat for p in r["pairwise_forced_gaps"]]
    stable = (None if not reversal_states or any(x is None for x in reversal_states)
              else True if all(reversal_states) else False if not any(reversal_states)
              else "MIXED_ACROSS_PAIRS_OR_REPEATS")
    return {
        "per_repeat": per_repeat,
        "all_pairwise_reversals_consistent": stable,
        "interpretation": "Forced root searches compare the named candidates; unrestricted searches independently report the engine's best root move. A forced-search gap is not the same object as unrestricted root ranking.",
        "scope": "finite-depth UCI observations; nominal depth is not exhaustive minimax depth or a statistical confidence interval",
    }


def _contrast_input(base_fen, rights_a, rights_b, candidates, records, repeat, engine_label, scope="root"):
    worlds = []
    observed_depths = set()
    for world, rights in (("A", rights_a), ("B", rights_b)):
        rows = [r for r in records if r["scope"] == scope and r["repeat"] == repeat
                and r["world"] == world and r["kind"] == "forced"]
        by_candidate = {r["candidate"]: r for r in rows}
        forced = []
        for candidate in candidates:
            row = by_candidate.get(candidate)
            if row is None or not _exact(row) or type(row["nodes"]) is not int or row["nodes"] < 1:
                return {"status": "HOLD_NONFINITE_OR_INCOMPLETE", "input": None}
            forced.append({k: row[k] for k in ("candidate", "cp", "depth", "nodes", "bound", "pv")})
            forced[-1]["move"] = forced[-1].pop("candidate")
            observed_depths.add(row["depth"])
        fen = next((r["fen"] for r in records if r["scope"] == scope and r["world"] == world), None)
        if fen is None:
            return {"status": "HOLD_MISSING_WORLD", "input": None}
        worlds.append({"fen": fen, "forced": forced})
    if len(observed_depths) != 1:
        return {"status": "HOLD_INCOMPARABLE_DEPTHS", "input": None}
    return {
        "status": "READY",
        "input": {
            "fen": base_fen, "rights_a": rights_a, "rights_b": rights_b,
            "lines": [], "candidates": candidates,
            "observed": {"engine": engine_label[:200], "worlds": worlds},
        },
    }


def _probe_boards(factory, fens, rights_a, rights_b, line):
    boards = [_board(factory, fens[0], rights_a), _board(factory, fens[1], rights_b)]
    sans = []
    for b in boards:
        row = []
        for token in line:
            move = b.parse_uci(token)
            row.append(b.san(move))
            b.push(move)
        sans.append(row)
    fa, fb = [b.fen(en_passant="fen").split() for b in boards]
    require(len(fa) == 6 and len(fb) == 6
            and fa[0] == fb[0] and fa[1] == fb[1] and fa[3:] == fb[3:],
            "RULE_STATE_PROBE_POSITION_MISMATCH")
    return boards, sans, fa, fb


def run_experiment(data, engine, provenance, *, board_factory=None,
                   limit_factory=None, info_all=None, root_multipv=1):
    if board_factory is None or limit_factory is None or info_all is None:
        import chess
        board_factory = board_factory or chess.Board
        limit_factory = limit_factory or (lambda depth: chess.engine.Limit(depth=depth))
        info_all = chess.engine.INFO_ALL if info_all is None else info_all
    require(type(root_multipv) is int and 1 <= root_multipv <= 5, "RULE_STATE_MULTIPV")
    fens, candidates, depth, repeats, probes = _validate(data)
    rights_a, rights_b = data["rights_a"], data["rights_b"]
    boards = [_board(board_factory, fens[0], rights_a),
              _board(board_factory, fens[1], rights_b)]
    for b in boards:
        for candidate in candidates:
            b.parse_uci(candidate)
    records = []
    for repeat in range(1, repeats + 1):
        jobs = ([(0, None), (1, None), (0, candidates[0]), (1, candidates[1]),
                 (1, candidates[0]), (0, candidates[1])] if repeat % 2
                else [(1, None), (0, None), (1, candidates[1]), (0, candidates[0]),
                      (0, candidates[1]), (1, candidates[0])])
        for wi, candidate in jobs:
            records.append(_run_one(engine, boards[wi], limit_factory, info_all,
                world=("A", "B")[wi], repeat=repeat,
                kind="unrestricted" if candidate is None else "forced",
                candidate=candidate, depth=depth, scope="root",
                multipv=root_multipv if candidate is None else 1))

    root_summary = _summary(records, candidates, repeats)
    engine_label = str(provenance.get("engine_name", "Stockfish")) + " / " + str(
        provenance.get("engine_binary_sha256", "binary hash unavailable"))[:16]
    base_fen = boards[0].fen(en_passant="fen")
    state_inputs = [_contrast_input(base_fen, rights_a, rights_b, candidates,
                                    records, r, engine_label)
                    for r in range(1, repeats + 1)]
    probe_results = []
    for probe in probes:
        pboards, sans, fa, fb = _probe_boards(board_factory, fens, rights_a, rights_b, probe["line"])
        for b in pboards:
            for candidate in probe["candidates"]:
                b.parse_uci(candidate)
        probe_records = []
        for repeat in range(1, repeats + 1):
            world_order = (0, 1) if repeat % 2 else (1, 0)
            for wi in world_order:
                probe_records.append(_run_one(engine, pboards[wi], limit_factory, info_all,
                    world=("A", "B")[wi], repeat=repeat, kind="unrestricted",
                    candidate=None, depth=probe["depth"], scope=probe["id"],
                    multipv=root_multipv))
            forced_jobs = ([(0, c) for c in probe["candidates"]]
                           + [(1, c) for c in reversed(probe["candidates"])]
                           if repeat % 2 else
                           [(1, c) for c in reversed(probe["candidates"])]
                           + [(0, c) for c in probe["candidates"]])
            for wi, candidate in forced_jobs:
                probe_records.append(_run_one(engine, pboards[wi], limit_factory, info_all,
                    world=("A", "B")[wi], repeat=repeat, kind="forced",
                    candidate=candidate, depth=probe["depth"], scope=probe["id"]))
        probe_summary = _summary(probe_records, probe["candidates"], repeats)
        probe_inputs = []
        if fa[2] != fb[2]:
            for repeat in range(1, repeats + 1):
                probe_inputs.append(_contrast_input(
                    " ".join(fa), fa[2], fb[2], probe["candidates"],
                    probe_records, repeat, engine_label, scope=probe["id"]))
        else:
            probe_inputs = [{"status": "HOLD_RIGHTS_CONVERGED", "input": None}]
        strategy_trees = []
        strategy_tree_queries = 0
        if probe.get("strategy_tree") is not None:
            from c3x_recursive_strategy import produce as produce_tree
            from c3x_evidence_strategy_commentary import annotate, markdown as strategy_markdown
            from c3x_concept_contrast import contrast as concept_contrast, markdown_append as concept_markdown
            tree_spec = probe["strategy_tree"]
            tree_pair = tree_spec["candidates"]
            for wi, world in enumerate(("A", "B")):
                source_tree = produce_tree(pboards[wi], tree_pair[0], tree_pair[1], engine,
                    k=tree_spec["k"], depth=tree_spec["depth"], engine_provenance=provenance)
                annotated = annotate(source_tree)
                concepts = concept_contrast(pboards[wi], tree_pair[0], tree_pair[1])
                strategy_trees.append({
                    "world": world, "rights": (fa[2], fb[2])[wi],
                    "root_fen": pboards[wi].fen(en_passant="fen"),
                    "source_tree": source_tree, "conditional_annotations": annotated,
                    "conditional_markdown": strategy_markdown(annotated),
                    "concept_contrast": concepts, "concept_markdown": concept_markdown(concepts),
                    "interpretation_limit": "Top-k source-engine branches plus rule-replayed annotations and explicit symbolic facts; not all replies, independent engine validation, or causal proof of the source evaluation.",
                })
                strategy_tree_queries += sum(
                    x["source_work_estimate"]["opponent_queries"] + x["source_work_estimate"]["player_queries"]
                    for x in source_tree["roots"])
        probe_results.append({
            "id": probe["id"], "prefix_uci": probe["line"],
            "prefix_san": sans[0], "depth": probe["depth"],
            "fen_A_after_prefix": " ".join(fa), "fen_B_after_prefix": " ".join(fb),
            "rights_after": {"A": fa[2], "B": fb[2]},
            "rights_converged": fa[2] == fb[2],
            "position_identity_except_rights": True,
            "candidates": probe["candidates"], "summary": probe_summary,
            "searches": probe_records, "state_contrast_inputs": probe_inputs,
            "strategy_tree_spec": probe["strategy_tree"], "strategy_trees": strategy_trees,
            "strategy_tree_engine_query_count": strategy_tree_queries,
        })
    return {
        "schema": "c3x-rule-state-native-search-v1",
        "input": {"fen": data["fen"], "rights_a": rights_a, "rights_b": rights_b,
                  "candidates": candidates, "depth": depth, "repeats": repeats},
        "engine_provenance": provenance,
        "search_policy": {
            "profile": provenance.get("evaluation_mode"),
            "one_search_process": True, "threads": provenance.get("threads"),
            "hash_mib": provenance.get("hash_mib"), "multipv": root_multipv,
            "root_multipv": root_multipv, "forced_candidate_multipv": 1,
            "multipv_width_changes_search_allocation": True,
            "cross_width_cp_comparison": "NOT_COMPARABLE",
            "fresh_uci_game_each_search": True, "hash_reset_between_searches": True,
            "root_modes": ["unrestricted", "each_candidate_forced_separately"],
            "history_scope": "FEN only; pre-FEN repetition history is unknown",
        },
        "root_multipv": root_multipv,
        "summary": root_summary, "searches": records,
        "state_contrast_inputs": state_inputs,
        "continuation_probes": probe_results,
        "scope": "Actual engine observations only when this script is run locally with the supplied binary. Forced candidate scores and unrestricted best moves are separate observables. Depth is nominal, not exhaustive minimax; equal depth does not imply equal nodes or equal effort.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stockfish", required=True, help="Local Stockfish executable")
    parser.add_argument("--input-file", required=True, help="UTF-8 JSON rule-state experiment")
    parser.add_argument("--output", help="New UTF-8 JSON output; never overwrites")
    parser.add_argument("--contrast-output", help="Optional state-contrast input for repeat 1; never overwrites")
    parser.add_argument("--all-rights", action="store_true", help="Run all 16 root rights worlds (root-only input, no continuation probes or contrast export)")
    parser.add_argument("--root-multipv", type=int, default=1, help="Root MultiPV width (1-5); forced candidate searches remain single-PV")
    parser.add_argument("--depth-ladder", type=int, default=0, metavar="N",
                        help="With --all-rights: also run depths -N..+N and gate edges on noise and depth stability")
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--hash-mib", type=int, default=256)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input_file).read_bytes()
        if len(raw) > MAX_INPUT:
            raise ValueError("RULE_STATE_INPUT_TOO_LARGE")
        data = json.loads(raw.decode("utf-8-sig"))
        require(1 <= args.root_multipv <= 5, "RULE_STATE_MULTIPV")
        from c3x_analysis_application import NativeEngineSessions
        from c3x_explain_two_moves import evaluation_profile
        profile = evaluation_profile("engine-default", threads=args.threads, hash_mib=args.hash_mib)
        sessions = NativeEngineSessions(args.stockfish, profile)
        if args.output and args.contrast_output and Path(args.output).resolve()==Path(args.contrast_output).resolve():
            raise ValueError("RULE_STATE_OUTPUT_PATH_COLLISION")
        if args.output and Path(args.output).exists():
            raise ValueError("RULE_STATE_OUTPUT_EXISTS")
        if args.contrast_output and Path(args.contrast_output).exists():
            raise ValueError("RULE_STATE_CONTRAST_OUTPUT_EXISTS")
        if args.all_rights:
            _, candidates, depth, repeats, probes = _validate(data)
            require(not probes and not args.contrast_output, "FACTORIAL_ROOT_ONLY")
        require(args.depth_ladder == 0 or (args.all_rights and 1 <= args.depth_ladder <= 4 and depth > args.depth_ladder),
                "RULE_STATE_DEPTH_LADDER")
        with sessions.session() as (engine, provenance):
            if args.all_rights:
                import chess
                import chess.engine
                from c3x_rights_factorial import collect
                run = lambda at: collect(data["fen"], candidates, at, repeats,
                    lambda fen, rights: _board(chess.Board, fen, rights),
                    lambda board, **kw: _run_one(engine, board, lambda d: chess.engine.Limit(depth=d), chess.engine.INFO_ALL, **kw),
                    root_multipv=args.root_multipv)
                result = run(depth)
                result["engine_provenance"] = provenance
                result["search_policy"] = {"fresh_uci_game_each_search": True,
                    "multipv": args.root_multipv, "root_multipv": args.root_multipv,
                    "forced_candidate_multipv": 1, "multipv_width_changes_search_allocation": True,
                    "cross_width_cp_comparison": "NOT_COMPARABLE", "history_scope": "synthetic FEN only"}
                if __package__:
                    from .castling_edge_atlas import build_followup_plan, gate_depth_ladder
                else:
                    from castling_edge_atlas import build_followup_plan, gate_depth_ladder
                result["followup_plan"] = build_followup_plan(result)
                if args.depth_ladder:
                    others = [run(at) for at in range(depth - args.depth_ladder, depth + args.depth_ladder + 1) if at != depth]
                    result["depth_ladder"] = gate_depth_ladder([result, *others])
                    result["depth_ladder_searches"] = [row for other in others for row in other["searches"]]
            else:
                result = run_experiment(data, engine, provenance, root_multipv=args.root_multipv)
        encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        contrast_encoded = None
        if args.contrast_output:
            item=result["state_contrast_inputs"][0]
            if item["status"]!="READY":
                raise ValueError("RULE_STATE_CONTRAST_EXPORT_"+item["status"])
            contrast_encoded=json.dumps(item["input"], ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        if args.output:
            with Path(args.output).open("x", encoding="utf-8", newline="\n") as f:
                f.write(encoded)
        else:
            sys.stdout.write(encoded)
        if args.contrast_output:
            with Path(args.contrast_output).open("x", encoding="utf-8", newline="\n") as f:
                f.write(contrast_encoded)
        return 0
    except (ValueError, OSError, RuntimeError, TypeError, ImportError, KeyError) as exc:
        sys.stderr.write("C3X rule-state experiment: " + str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
