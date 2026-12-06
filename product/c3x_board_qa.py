"""Queen section 3.2 inspired executable board-grounded QA curriculum.

Four stages (static/dynamic, current/future), independent of any neural
model. This is a small original programmatic task generator and verifier,
not Queen's dataset, training, architecture or reported model performance.
"""
import chess

STAGES=("STATIC_CURRENT","DYNAMIC_CURRENT","STATIC_FUTURE","DYNAMIC_FUTURE")
QUERIES={"piece_at","legal_moves_from","legal_captures","legal_checks"}

def reconstruct(board,prefix):
    if len(prefix)>8:raise ValueError("QA_HORIZON")
    b=board.copy(stack=True)
    for u in prefix:
        m=chess.Move.from_uci(u)
        if b.is_game_over(claim_draw=False) or m not in b.legal_moves:raise ValueError("QA_ILLEGAL_PREFIX")
        b.push(m)
    return b

def answer(board,prefix,query):
    if not isinstance(query,dict) or query.get("kind") not in QUERIES:raise ValueError("QA_QUERY")
    kind=query["kind"]
    fields={"kind","square"} if kind in ("piece_at","legal_moves_from") else {"kind"}
    if set(query)!=fields:raise ValueError("QA_FIELDS")
    b=reconstruct(board,prefix)
    square=chess.parse_square(query["square"]) if "square" in query else None
    if kind=="piece_at":
        p=b.piece_at(square)
        return None if p is None else p.symbol()
    legal=[] if b.is_game_over(claim_draw=False) else list(b.legal_moves)
    if kind=="legal_moves_from":return sorted(m.uci() for m in legal if m.from_square==square)
    if kind=="legal_captures":return sorted(m.uci() for m in legal if b.is_capture(m))
    return sorted(m.uci() for m in legal if b.gives_check(m))

def examples(board,pv):
    prefixes=[[]]
    if pv:
        prefixes.append(list(pv[:min(4,len(pv))]))
    rows=[]
    for prefix in prefixes:
        b=reconstruct(board,prefix)
        # Deterministic varied square choices: include occupied and empty,
        # and a current side's piece where available.
        occupied=sorted(b.piece_map())
        empty=sorted(set(chess.SQUARES)-set(occupied))
        own=sorted(s for s in occupied if b.color_at(s)==b.turn)
        qs=[{"kind":"piece_at","square":chess.square_name(s)} for s in (occupied[:1]+empty[:1])]
        qs += [{"kind":"legal_moves_from","square":chess.square_name(s)} for s in own[:1]]
        qs += [{"kind":"legal_captures"},{"kind":"legal_checks"}]
        for q in qs:
            stage=("STATIC" if q["kind"]=="piece_at" else "DYNAMIC")+("_FUTURE" if prefix else "_CURRENT")
            rows.append({"stage":stage,"prefix":prefix,"query":q,"answer":answer(board,prefix,q)})
    return rows

def verify(board,example,proposed):
    expected=answer(board,example["prefix"],example["query"])
    if isinstance(expected,list):
        # Order immaterial; duplicates or extra moves are incorrect.
        ok=isinstance(proposed,list) and all(isinstance(x,str) for x in proposed) and sorted(proposed)==expected
    else:ok=proposed==expected
    return {"correct":ok,"expected":expected,
            "scope":"exact board state or legal action fact; not strategic quality"}
