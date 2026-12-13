"""Exact bounded legal-history lattice for the sixteen initial castling states.
No learned evaluation or engine search. SF16 source input indices are compared
only on common positions; future history counts are not strategic scores.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from harness.c3x_rule_oracle import Board, START, legal, push, parse_move, uci
from nnue_transformer import indices

FLAGS = 'KQkq'
LINES = {
    'italian': 'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 e1g1 f8c5 d2d3 e8g8',
    'qgd_b4': 'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 b2b4',
    'double_long': 'd2d4 d7d5 b1c3 b8c6 c1f4 c8f5 d1d2 d8d7 e1c1 e8c8',
    'qgd_black_short': 'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 g1f3 f8e7 c1g5 e8g8 e2e3',
}


def rights(mask):
    return ''.join(c for i,c in enumerate(FLAGS) if mask & (1 << i))


def required(board, move):
    f,t,_ = move
    if board.b[f].lower() == 'k' and abs(f-t) == 2:
        return 1 << FLAGS.index(('K' if t > f else 'Q') if board.turn == 1 else ('k' if t > f else 'q'))
    return 0


def histogram(board, horizon, prefix_mask=0):
    """Count complete move histories by the initial rights they actually use."""
    if not 0 <= horizon <= 3:
        raise ValueError('HORIZON')
    out = [0]*16
    def visit(b, depth, mask):
        if depth == 0:
            out[mask] += 1
            return
        for m in legal(b):
            visit(push(b,m), depth-1, mask | required(b,m))
    visit(board,horizon,prefix_mask)
    return out


def zeta(hist):
    v = list(hist)
    for i in range(4):
        for m in range(16):
            if m & (1 << i):
                v[m] += v[m ^ (1 << i)]
    return v


def mobius(values):
    """Exact factorial contrasts of any complete sixteen-cell numeric table."""
    if len(values) != 16 or any(type(v) is not int for v in values):
        raise ValueError('COMPLETE_INTEGER_TABLE')
    v = list(values)
    for i in range(4):
        for m in range(16):
            if m & (1 << i):
                v[m] -= v[m ^ (1 << i)]
    return v


def analyze_line(name, seq, horizon=2):
    board = Board.parse(START)
    worlds = {m: replace(board,rights=rights(m)) for m in range(16)}
    need = 0; frames = []; feature_checks = 0
    for ply in range(len(seq)+1):
        moves = legal(board)
        expected = {m for m in range(16) if m & need == need}
        if set(worlds) != expected:
            raise ValueError('PREFIX_SUPPORT')
        full_features = [indices(board,p) for p in (1,-1)]
        for m,b in worlds.items():
            if (b.b,b.turn,b.ep,b.half,b.full) != (board.b,board.turn,board.ep,board.half,board.full):
                raise ValueError('COMMON_POSITION')
            if [indices(b,p) for p in (1,-1)] != full_features:
                raise ValueError('SF16_INPUT_INVARIANCE')
            feature_checks += 1
            actual = set(legal(b))
            predicted = {x for x in moves if required(board,x) & m == required(board,x)}
            if actual != predicted:
                raise ValueError('LEGAL_SET')
        h = histogram(board,horizon,need); counts = zeta(h)
        if mobius(counts) != h:
            raise ValueError('FACTORIAL')
        frames.append(dict(ply=ply,fen=board.fen(),prefix_required=need,worlds=len(worlds),
            castles=[uci(m) for m in moves if required(board,m)],histogram=h,counts=counts))
        if ply == len(seq):
            break
        move = parse_move(seq[ply])
        if move not in moves:
            raise ValueError('ILLEGAL_REFERENCE_LINE')
        need |= required(board,move)
        worlds = {m:push(b,move) for m,b in worlds.items() if move in legal(b)}
        board = push(board,move)
    return dict(name=name,line=seq,feature_checks=feature_checks,frames=frames)


def run(horizon=2):
    rows = [analyze_line(k,v.split(),horizon) for k,v in LINES.items()]
    return dict(schema='c3x-castling-lattice-v1',scope='illustrative legal opening paths, complete bounded move histories; no engine value or search; source SF16 feature identity only',
        horizon=horizon,worlds=[rights(m) or '-' for m in range(16)],lines=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__);p.add_argument('--horizon',type=int,default=2);p.add_argument('--output',required=True);a=p.parse_args()
    r = run(a.horizon)
    with Path(a.output).open('x',encoding='utf-8') as f:
        json.dump(r,f,sort_keys=True,indent=2);f.write('\n')

if __name__ == '__main__':
    main()
