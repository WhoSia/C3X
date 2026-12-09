"""Read-only product view of an explicitly pinned research evidence archive.

No engine, chess library, research-code import, or execution of ZIP members.
The pinned receipt identifies archived observations, not causal truth.
"""
import hashlib
import io
import json
from pathlib import Path
import zipfile

ARCHIVE_SHA = "3816062d4199cea17ea0611eb4094aee60b051d11c37918bb9356b11d5f080fd"
RESULT_SHA = "59948dc7d27cd42ec21ae4d6054c76f9735c5c6cf1aa2be857b4ca80582d3877"
SOURCE_COMMIT = "82ed94ce4f5f1b033a6a30ef4c3750d30452fd57"
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_RESULT = 32 * 1024 * 1024
KINDS = ("all", "same-capture", "pawn-rook", "disagreement", "search-hold")
PIECES = dict(p="pawn", n="knight", b="bishop", r="rook", q="queen", k="king")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_archive(path):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_ARCHIVE + 1)
    require(len(raw) <= MAX_ARCHIVE, "EVIDENCE_ARCHIVE_SIZE")
    require(sha(raw) == ARCHIVE_SHA, "EVIDENCE_ARCHIVE_SHA")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.getinfo("result.json")
        require(info.file_size <= MAX_RESULT, "EVIDENCE_RESULT_SIZE")
        result = z.read(info)
    require(sha(result) == RESULT_SHA, "EVIDENCE_RESULT_SHA")
    data = json.loads(result)
    require(data["schema"] == "c3x-contrast-reason-v1", "EVIDENCE_SCHEMA")
    rows = data["rows"]
    require(len(rows) == 576 and len({r["case"] for r in rows}) == 576,
            "EVIDENCE_CASES")
    return rows


def provenance():
    return dict(archive_sha256=ARCHIVE_SHA, result_sha256=RESULT_SHA,
                source_commit=SOURCE_COMMIT, authority="pinned archived observations",
                native_search_executed=False, causal_bridge_validated=False,
                learner_transfer_validated=False)


def sign(x):
    return (x > 0) - (x < 0)


def search_delta(row):
    s = row["search"]
    a, b = s["observed"]
    comparable = (a["kind"] == b["kind"] == "CP" and type(a["cp"]) is int
                  and type(b["cp"]) is int and a["depth"] == b["depth"])
    require(comparable == s["comparable"], "EVIDENCE_SEARCH_SCOPE")
    if not comparable:
        return None
    delta = a["cp"] - b["cp"]
    require(delta == s["delta_mover_cp"], "EVIDENCE_SEARCH_DELTA")
    return delta


def neural(row):
    if row["static_status"] != "VERIFIED":
        return dict(status="HOLD_MISSING", reason="Unavailable static trace")
    s = row["static"]
    # Twice the raw units, preserving half-integer cross-head contributions.
    parts = dict(activation=-sum(s["activation2"]), head=-sum(s["head2"]),
                 bias=-s["bias2"], skip=-s["skip2"])
    positional2 = sum(parts.values())
    require(positional2 == -s["positional_delta2"] == row["mover_positional_delta2"],
            "EVIDENCE_NEURAL_SUM")
    require(-s["psqt_delta"] == row["mover_psqt_delta"], "EVIDENCE_PSQT")
    out = dict(status="ARCHIVED_EXACT_ARITHMETIC", buckets=s["buckets"],
               parts_raw_x2=parts, positional_raw_x2=positional2,
               psqt_raw_x2=2*row["mover_psqt_delta"],
               unit="twice raw units, root mover A minus B; not centipawns")
    if "paths" in row:
        p = row["paths"]
        groups = p["groups"]
        require(sum(g["sum_raw"] for g in groups) == p["paths"]*p["fc2_delta"],
                "EVIDENCE_PATH_SUM")
        out["allocation"] = dict(paths=p["paths"],
            sign_variable_groups=sum(g["sign_varies"] for g in groups),
            groups=[dict(group=g["group"], mean_numerator=-g["sum_raw"],
                         mean_denominator=p["paths"], min_raw=-g["max_raw"],
                         max_raw=-g["min_raw"]) for g in groups],
            scope="sampled substitution orders, not exact Shapley or chess concepts")
    return out


def relation(row, n, delta):
    if delta is None or n["status"] != "ARCHIVED_EXACT_ARITHMETIC":
        return "HOLD_MISSING_COMPARISON"
    raw = n["positional_raw_x2"] + n["psqt_raw_x2"]
    if not raw or not delta:
        return "TIE_IN_ONE_OR_BOTH"
    return "AGREEMENT" if sign(raw) == sign(delta) else "DISAGREEMENT"


def brief(row):
    a, b = row["facts"]
    require([a["uci"], b["uci"]] == row["pair"], "EVIDENCE_PAIR")
    aa, bb = set(a["replies"]), set(b["replies"])
    require(len(aa) == a["reply_count"] and len(bb) == b["reply_count"], "EVIDENCE_REPLIES")
    require(sorted(aa-bb) == row["reply_a_only"] and sorted(bb-aa) == row["reply_b_only"],
            "EVIDENCE_REPLY_DIFF")
    n = neural(row)
    delta = search_delta(row)
    rel = relation(row, n, delta)
    observations = []
    if row["same_capture"]:
        observations.append(f"Both candidates capture the same {PIECES[a['victim'].lower()]} on {a['victim_square']} using different piece types.")
    for label, f, only in (("A", a, row["reply_a_only"]), ("B", b, row["reply_b_only"])):
        observations.append(f"After {label} ({f['uci']}), the opponent has {f['reply_count']} legal replies; branch-exclusive replies: {', '.join(only) or 'none'}.")
    if delta is None:
        observations.append("Search comparison withheld: finite CP scores at equal reported depth are unavailable.")
    else:
        observations.append(f"Archived finite equal-depth search A-B: {delta:+d} cp, root-mover view; not a proof of optimal play.")
    if n["status"] == "ARCHIVED_EXACT_ARITHMETIC":
        observations.append(f"Archived raw positional A-B: {n['positional_raw_x2']/2:+g}; raw PSQT A-B: {n['psqt_raw_x2']/2:+g}. These are not cp.")
    if rel == "DISAGREEMENT":
        observations.append("The unweighted raw positional+PSQT proxy and finite search disagree in direction; do not use the proxy to justify the search choice.")
    observations.append("Board facts and neural arithmetic are separate observations. No causal link to the search preference has been established.")
    return dict(schema="c3x-archived-evidence-brief-v1", case=row["case"], fen=row["fen"],
                pair=row["pair"], split=row["split"], provenance=provenance(),
                chess=dict(candidates=row["facts"], a_only=row["reply_a_only"], b_only=row["reply_b_only"],
                           scope="archived rule enumeration; no fresh legal replay"),
                neural=n, search=dict(observed=row["search"]["observed"], delta_mover_cp=delta,
                                      scope="archived finite searches; same reported depth only"),
                proxy_relation=rel, observations=observations,
                explanation_status="OBSERVATIONS_ONLY_CAUSAL_HOLD")


def query(rows, *, case=None, kind="all", offset=0, limit=20):
    require(kind in KINDS and type(offset) is int and offset >= 0 and type(limit) is int and 1 <= limit <= 100,
            "EVIDENCE_QUERY")
    if case is not None:
        require(kind == "all" and offset == 0, "EVIDENCE_CASE_FILTER")
        require(isinstance(case, str) and 8 <= len(case) <= 64 and all(c in "0123456789abcdef" for c in case), "EVIDENCE_CASE_PREFIX")
        selected = [r for r in rows if r["case"].startswith(case)]
        require(len(selected) == 1, "EVIDENCE_CASE_NOT_UNIQUE")
        return brief(selected[0])
    selected = []
    for r in sorted(rows, key=lambda r: r["case"]):
        delta = search_delta(r); n = neural(r); rel = relation(r,n,delta)
        if (kind == "all" or kind == "same-capture" and r["same_capture"]
                or kind == "pawn-rook" and r["pawn_rook"]
                or kind == "disagreement" and rel == "DISAGREEMENT"
                or kind == "search-hold" and delta is None):
            selected.append(dict(case=r["case"], pair=r["pair"], split=r["split"],
                                 search_delta_mover_cp=delta, proxy_relation=rel))
    return dict(schema="c3x-archived-evidence-index-v1", provenance=provenance(), kind=kind,
                total=len(selected), offset=offset, limit=limit, cases=selected[offset:offset+limit])
