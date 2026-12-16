"""Legal history ledger; measures actual observed events, not strategic intent."""
from collections import Counter
from concept_transition import transition
from bishop_geometry import profiles
from harness.c3x_rule_oracle import Board, legal, push, uci, sq, is_ep


def replay(fen, moves, *, max_plies=256):
    if type(max_plies) is not int or max_plies < 0:
        raise ValueError('HISTORY_LIMIT')
    root = state = Board.parse(fen)
    actors = {i: sq(i) for i, p in enumerate(state.b) if p != '.'}
    captured, promoted, events = Counter(), Counter(), []
    for depth, token in enumerate(moves, 1):
        if depth > max_plies:
            raise ValueError('HISTORY_LIMIT')
        choices = {uci(m): m for m in legal(state)}
        if not isinstance(token, str) or token not in choices:
            raise ValueError('HISTORY_ILLEGAL')
        move = choices[token]
        f, t, promo = move
        p, actor = state.b[f], actors.pop(f)
        victim_square = t-8*state.turn if is_ep(state, move) else t
        victim = state.b[victim_square]
        taken = None
        if victim != '.':
            taken = {'actor': actors.pop(victim_square), 'piece': victim, 'square': sq(victim_square)}
            captured[victim] += 1
        rook = None
        if p.lower() == 'k' and abs(t-f) == 2:
            rf, rt = (f+3,f+1) if t>f else (f-4,f-1)
            rook = actors.pop(rf)
            actors[rt] = rook
        actors[t] = actor
        child = push(state, move)
        if promo:
            promoted[p] -= 1
            promoted[child.b[t]] += 1
        if set(actors) != {i for i,v in enumerate(child.b) if v != '.'} or len(set(actors.values())) != len(actors):
            raise ValueError('HISTORY_ACTORS')
        events.append({'ply':depth,'uci':token,'actor':actor,'piece_before':p,
                       'piece_after':child.b[t],'capture':taken,'castle_rook_actor':rook,
                       'transition':transition(state.b,child.b),
                       'bishops':[{**vars(x),'actor':actors[x.square]} for x in profiles(child.b)]})
        state = child
    net = transition(root.b,state.b)
    if any(delta != promoted[p]-captured[p] for p,delta in net['inventory_delta'].items()):
        raise ValueError('HISTORY_INVENTORY')
    return {'schema':'c3x-concept-history-v1','events':events,'net':net,
            'captures':dict(captured),'promotion_delta':dict(promoted),'final_fen':state.fen(),
            'scope':'observed legal prefix; no forced exchange, evaluation, or strategic intent claim'}
