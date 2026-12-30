"""Sixteen castling-rights worlds (4-bit KQkq): validity, symmetry, the
rights-loss transition graph and a pure-Python static-evaluation baseline.

No Stockfish binary, no NNUE weights and no search are used. Every score from
this module is a hand-set deterministic baseline, not an engine or learned
evaluation. The rights term reads the mask and the currently legal castling
moves; material and placement never read the rights field.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / 'product')]
from harness.c3x_rule_oracle import Board, START, legal, push, parse_move, uci, idx
from product.c3x_rights_factorial import effects, rights

RIGHTS = 'KQkq'
HOME = {'K': ('e1', 'h1', 'R'), 'Q': ('e1', 'a1', 'R'),
        'k': ('e8', 'h8', 'r'), 'q': ('e8', 'a8', 'r')}
HOME_BIT = {idx('h1'): 1, idx('a1'): 2, idx('h8'): 4, idx('a8'): 8}
SPARSE = 'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'
CAPTURE_FENS = ('r3k2r/8/8/8/8/8/1B6/R3K2R w KQkq - 0 1',   # b2h8 clears k alone
                'r3k2r/8/8/8/8/8/6B1/R3K2R w KQkq - 0 1')  # g2a8 clears q alone
# Same four legal opening paths as research/active/inspector/castling_lattice.py
# (copied: that module imports numpy, which the smoke suite blocks).
LINES = {
    'italian': 'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 e1g1 f8c5 d2d3 e8g8',
    'qgd_b4': 'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 b2b4',
    'double_long': 'd2d4 d7d5 b1c3 b8c6 c1f4 c8f5 d1d2 d8d7 e1c1 e8c8',
    'qgd_black_short': 'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 g1f3 f8e7 c1g5 e8g8 e2e3',
}


def mask(world):
    """Canonical rights string ('-', 'K', 'KQ', ...) -> 4-bit mask."""
    if world == '-':
        return 0
    if (not isinstance(world, str) or not world or len(set(world)) != len(world)
            or any(c not in RIGHTS for c in world)):
        raise ValueError('CASTLING_WORLD')
    m = sum(1 << RIGHTS.index(c) for c in world)
    if rights(m) != world:
        raise ValueError('CASTLING_WORLD_NONCANONICAL')
    return m


def world(m):
    return rights(m) or '-'


def board_world(board, m):
    return replace(board, rights=rights(m))


def available(board):
    """Bits whose king and rook still stand on their home squares."""
    out = 0
    for i, f in enumerate(RIGHTS):
        ks, rs, rook = HOME[f]
        if board.b[idx(ks)] == ('K' if f.isupper() else 'k') and board.b[idx(rs)] == rook:
            out |= 1 << i
    return out


def validity(board):
    """Which of the 16 masks this position can legally assert."""
    asserted, avail = mask(board.rights or '-'), available(board)
    invalid = asserted & ~avail
    legal_masks = [m for m in range(16) if m & ~avail == 0]
    return dict(asserted=world(asserted), available=world(avail),
                invalid_flags=world(invalid), valid=invalid == 0,
                legal_masks=legal_masks, legal_worlds=[world(m) for m in legal_masks])


COLOR_BIT = tuple(RIGHTS.index(c.swapcase()) for c in RIGHTS)


def color_swap_mask(m):
    return sum(1 << COLOR_BIT[i] for i in range(4) if m & (1 << i))


def flip_sq(i):
    return i ^ 56


def color_swap(board):
    """Swap colours and flip ranks: the one board symmetry of chess with castling.

    A file mirror (a<->h) is NOT one: it moves the king off the e-file, so the
    mirrored mask is rejected by validity() although the 4-cube of masks has
    all 24 bit permutations as abstract automorphisms.
    """
    b = ''.join(board.b[flip_sq(i)].swapcase() for i in range(64))
    ep = None if board.ep is None else flip_sq(board.ep)
    return Board(b, -board.turn, rights(color_swap_mask(mask(board.rights or '-'))),
                 ep, board.half, board.full)


def flip_move(m):
    return (flip_sq(m[0]), flip_sq(m[1]), m[2])


def predicted_loss(board, move):
    """Bits a move must clear under the orthodox rules, before intersect mask."""
    f, t, _ = move
    p, cap = board.b[f].lower(), board.b[t].lower()
    bits = 0
    if p == 'k':
        bits |= 0b0011 if board.turn == 1 else 0b1100
    if p == 'r' and f in HOME_BIT:
        bits |= HOME_BIT[f]
    if cap == 'r' and t in HOME_BIT:
        bits |= HOME_BIT[t]
    return bits


def move_kind(board, move, lost):
    f, t, _ = move
    p, cap = board.b[f].lower(), board.b[t].lower()
    if p == 'k' and abs(f - t) == 2:
        return 'CASTLING'
    kinds = []
    if p == 'k':
        kinds.append('KING_MOVE')
    if p == 'r' and f in HOME_BIT:
        kinds.append('ROOK_MOVE')
    if cap == 'r' and t in HOME_BIT:
        kinds.append('ROOK_CAPTURE')
    return '+'.join(kinds) if kinds else 'OTHER'


def events(board):
    """Every legal move of this position with its before/after rights mask."""
    before = mask(board.rights or '-')
    rows = []
    for m in legal(board):
        after = mask(push(board, m).rights or '-')
        lost = before & ~after
        if lost != predicted_loss(board, m) & before:
            raise ValueError('CASTLING_TRANSITION_RULE')
        rows.append(dict(move=uci(m), kind=move_kind(board, m, lost),
                         before=world(before), after=world(after), lost=world(lost)))
    return rows


def transition_graph(board):
    """Union of legal-move transitions over every legal world of this position."""
    avail = available(board)
    nodes = [m for m in range(16) if m & ~avail == 0]
    edges = []
    for m in nodes:
        for mv in legal(board_world(board, m)):
            after = mask(push(board_world(board, m), mv).rights or '-')
            if after & ~m or after != m & ~predicted_loss(board, mv):
                raise ValueError('CASTLING_GRAPH_EQUIVARIANCE')
            edges.append((m, after, move_kind(board, mv, m & ~after), uci(mv)))
    return dict(nodes=nodes, edges=edges)


def clearing_line(m):
    """A legal 8-ply line from START whose final position asserts exactly mask m."""
    lost = ~m & 15
    white, black = [], []
    for flag, seq, pool in (('K', ('h2h4', 'h1h3'), white), ('Q', ('a2a4', 'a1a3'), white),
                            ('k', ('h7h5', 'h8h6'), black), ('q', ('a7a5', 'a8a6'), black)):
        if lost & (1 << RIGHTS.index(flag)):
            pool.extend(seq)
    fill = {id(white): ('g1f3', 'f3g1'), id(black): ('g8f6', 'f6g8')}
    for pool in (white, black):
        while len(pool) < 4:
            pool.extend(fill[id(pool)][:4 - len(pool)])
    return [u for pair in zip(white, black) for u in pair]


def reachability(m):
    """Play clearing_line(m) from START; return the final board or raise."""
    b = Board.parse(START)
    for u in clearing_line(m):
        mv = parse_move(u)
        if mv not in legal(b):
            raise ValueError('CASTLING_CLEARING_LINE_ILLEGAL')
        b = push(b, mv)
    if mask(b.rights or '-') != m:
        raise ValueError('CASTLING_CLEARING_LINE_MASK')
    return b


def fen_suite():
    """Legal FENs covering all 16 masks, every event kind and invalid rights."""
    rows = [dict(id=f'mask-{m:04b}', fen=SPARSE.replace('KQkq', world(m)), tag='mask', mask=m)
            for m in range(16)]
    rows += [
        dict(id='castle-K', fen=SPARSE, tag='CASTLING', notes='e1g1 clears K and Q, needs K'),
        dict(id='castle-Q', fen=SPARSE, tag='CASTLING', notes='e1c1 clears K and Q, needs Q'),
        dict(id='king-move', fen=SPARSE, tag='KING_MOVE', notes='e1e2 clears K and Q'),
        dict(id='rook-move', fen=SPARSE, tag='ROOK_MOVE', notes='h1h3 clears K only'),
        dict(id='rook-capture-k', fen=CAPTURE_FENS[0], tag='ROOK_CAPTURE',
             notes='b2h8 takes the h8 rook, clears k only'),
        dict(id='rook-capture-q', fen=CAPTURE_FENS[1], tag='ROOK_CAPTURE',
             notes='g2a8 takes the a8 rook, clears q only'),
        dict(id='rook-move-capture', fen=SPARSE, tag='ROOK_MOVE+ROOK_CAPTURE', notes='a1a8 clears Q and q'),
        dict(id='castled-white', fen='r3k2r/8/8/8/8/8/8/R4RK1 b kq - 0 1', tag='mask', mask=12),
        dict(id='castled-both', fen='r4rk1/8/8/8/8/8/8/R4RK1 w - - 0 1', tag='mask', mask=0),
        dict(id='invalid-missing-rook', fen='r3k2r/8/8/8/8/8/8/R3K3 w KQkq - 0 1', tag='INVALID',
             notes='K asserted without the h1 rook'),
        dict(id='invalid-no-rooks', fen='4k3/8/8/8/8/8/8/4K3 w KQkq - 0 1', tag='INVALID',
             notes='no rook on any corner'),
    ]
    return rows


def hypercube_edges():
    """Single-bit loss edges over the suite and its colour swaps (all 32 of the 4-cube)."""
    out = set()
    for fen in (SPARSE, *CAPTURE_FENS):
        b = Board.parse(fen)
        for board, flip in ((b, False), (color_swap(b), True)):
            for a, after, _, _ in transition_graph(board)['edges']:
                if a != after and bin(a ^ after).count('1') == 1:
                    out.add((color_swap_mask(a), color_swap_mask(after)) if flip else (a, after))
    return out


# --- pure-Python synthetic static baseline (hand-set coefficients, cp) ---
MATERIAL = {'P': 100, 'N': 320, 'B': 330, 'R': 500, 'Q': 900, 'K': 0}
WING = (0, 12, 18)      # one right / both rights of one side; 18 < 2*12
CASTLE_NOW = 6          # per castling move legal for a side right now


def centrality(i):
    return (14 - abs(2 * (i % 8) - 7) - abs(2 * (i // 8) - 7)) // 2


def placement(board):
    total = 0
    for i, p in enumerate(board.b):
        if p == '.':
            continue
        k, c = p.lower(), 1 if p.isupper() else -1
        if k == 'p':
            adv = i // 8 if c == 1 else 7 - i // 8
            v = 5 * max(0, adv - 1)
        else:
            v = {'n': 4, 'b': 2, 'r': 1, 'q': 1, 'k': 0}[k] * centrality(i)
        total += c * v
    return total


def castling_now(board, side):
    pool = legal(board if board.turn == side else replace(board, turn=side))
    king = 'K' if side == 1 else 'k'
    return sum(1 for m in pool if board.b[m[0]] == king and abs(m[0] - m[1]) == 2)


def rights_term(board):
    m = mask(board.rights or '-')
    wing = WING[bin(m & 3).count('1')] - WING[bin(m >> 2).count('1')]
    return wing + CASTLE_NOW * (castling_now(board, 1) - castling_now(board, -1))


def static_eval(board):
    mat = sum((1 if p.isupper() else -1) * MATERIAL[p.upper()] for p in board.b if p != '.')
    pla, rig = placement(board), rights_term(board)
    return dict(material=mat, placement=pla, rights=rig, white_cp=mat + pla + rig)


def factorial(board):
    """16-world table (unavailable bits collapse) and its exact Mobius effects."""
    avail = available(board)
    table = [static_eval(board_world(board, m & avail))['white_cp'] for m in range(16)]
    return dict(available=world(avail), table=table, effects=effects(table))


def loss_deltas(board):
    """Mover-POV static deltas of every legal move that clears at least one right."""
    before = mask(board.rights or '-')
    ev0 = static_eval(board)
    t, rows = board.turn, []
    for mv in legal(board):
        child = push(board, mv)
        lost = before & ~mask(child.rights or '-')
        if not lost:
            continue
        ev1 = static_eval(child)
        dmat = (ev1['material'] - ev0['material']) * t
        dpla = (ev1['placement'] - ev0['placement']) * t
        drig = (ev1['rights'] - ev0['rights']) * t
        cf = (static_eval(board_world(board, before & ~lost))['rights'] - ev0['rights']) * t
        rows.append(dict(move=uci(mv), kind=move_kind(board, mv, lost), lost=world(lost),
                         delta=dmat + dpla + drig, material=dmat, placement=dpla,
                         rights_delta=drig, rights_counterfactual=cf))
    return rows


def measurement_positions():
    rows = [dict(id='sparse', source='synthetic sparse home position', ply=0, fen=SPARSE)]
    for name, line in LINES.items():
        b = Board.parse(START)
        for i, u in enumerate(line.split(), 1):
            mv = parse_move(u)
            if mv not in legal(b):
                raise ValueError('CASTLING_LINE_ILLEGAL')
            b = push(b, mv)
            rows.append(dict(id=f'{name}-{i:02d}', source=name, ply=i, fen=b.fen()))
    return [dict(meta, board=Board.parse(meta['fen'])) for meta in rows]


def symmetry_witness(board):
    """Colour-swap equivariance of legal moves, successors and static eval."""
    sb, moves = color_swap(board), legal(board)
    ok = (mask(sb.rights or '-') == color_swap_mask(mask(board.rights or '-'))
          and set(legal(sb)) == {flip_move(m) for m in moves}
          and static_eval(sb)['white_cp'] == -static_eval(board)['white_cp'])
    for m in moves:
        a, b = color_swap(push(board, m)), push(sb, flip_move(m))
        ok = ok and (a.b, a.turn, a.rights, a.ep, a.half) == (b.b, b.turn, b.rights, b.ep, b.half)
    return dict(moves=len(moves), ok=ok)


def aggregate(positions):
    by_kind, by_lost, marg, anch = {}, {}, {}, {}
    for p in positions:
        for e in p['loss_events']:
            for table, key in ((by_kind, e['kind']), (by_lost, e['lost'])):
                a = table.setdefault(key, dict(n=0, delta=0, rights_delta=0, rights_counterfactual=0))
                a['n'] += 1
                for k in ('delta', 'rights_delta', 'rights_counterfactual'):
                    a[k] += e[k]
        for k, v in p['marginal_effects'].items():
            if k in p['available']:
                marg.setdefault(k, []).append(v)
        for k, v in p['anchored_terms'].items():
            if all(c in p['available'] for c in k):
                anch.setdefault(k, []).append(v)
    mean = lambda d: {k: dict(n=len(v), mean=sum(v) / len(v)) for k, v in sorted(d.items())}
    return dict(positions=len(positions), loss_events=sum(len(p['loss_events']) for p in positions),
                by_kind=by_kind, by_lost=by_lost,
                marginal_effect_mean=mean(marg), anchored_term_mean=mean(anch))


def measure():
    positions, skipped = [], 0
    for row in measurement_positions():
        b, val = row['board'], validity(row['board'])
        if val['available'] == '-':
            skipped += 1
            continue
        e = factorial(b)['effects']
        positions.append(dict(id=row['id'], source=row['source'], fen=row['fen'],
                              asserted=val['asserted'], available=val['available'],
                              valid=val['valid'], legal_worlds=len(val['legal_worlds']),
                              baseline=e['baseline'], full_minus_none=e['full_minus_none'],
                              marginal_effects={k: v['numerator'] / v['denominator']
                                                for k, v in e['marginal_effects'].items()},
                              anchored_terms={k: v for k, v in e['anchored_terms'].items() if v},
                              loss_events=loss_deltas(b)))
    sym = [symmetry_witness(r['board']) for r in measurement_positions()]
    g = transition_graph(Board.parse(SPARSE))
    coverage = dict(fen_rows=len(fen_suite()),
                    masks_covered={r['mask'] for r in fen_suite() if r['tag'] == 'mask'},
                    clearing_lines=sum(1 for m in range(16) if reachability(m)),
                    hypercube_single_bit_edges=len(hypercube_edges()),
                    symmetry_positions=len(sym), symmetry_moves=sum(s['moves'] for s in sym),
                    symmetry_failures=sum(not s['ok'] for s in sym),
                    sparse_graph_nodes=len(g['nodes']), sparse_graph_edges=len(g['edges']))
    coverage['masks_covered'] = len(coverage['masks_covered'])
    return dict(schema='c3x-castling-sixteen-v1',
                scope=('pure-Python synthetic static baseline (material + placement + hand-set '
                       'rights term); no Stockfish, no NNUE weights, no search, no game history'),
                coefficients=dict(material=MATERIAL, wing=list(WING), castle_now=CASTLE_NOW),
                coverage=coverage, positions_measured=len(positions),
                positions_skipped_no_rights=skipped, aggregate=aggregate(positions),
                positions=positions)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    with Path(a.output).open('x', encoding='utf-8') as f:
        json.dump(measure(), f, sort_keys=True, indent=1)
        f.write('\n')


if __name__ == '__main__':
    main()
