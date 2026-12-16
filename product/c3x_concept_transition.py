"""Occupancy-level concept features for legally replayed candidate histories.

No move legality, engine evaluation or exchange intent is inferred here.
Net inventory differences include promotions; contacts are geometric.
"""
if __package__:
    from .c3x_bishop_geometry import profiles
else:
    from c3x_bishop_geometry import profiles

PIECES = 'PNBRQ'


def snapshot(board):
    bishops = profiles(board)  # validates occupancy
    material = {p: board.count(p) for p in PIECES + PIECES.lower()}
    files = {p: [sum(board[f+8*r] == p for r in range(8)) for f in range(8)]
             for p in ('P', 'p')}
    contacts = set()
    for i, p in enumerate(board):
        if p not in ('P', 'p'):
            continue
        rank = i//8 + (1 if p == 'P' else -1)
        if not 0 <= rank < 8:
            continue
        for file in (i%8-1, i%8+1):
            if 0 <= file < 8 and board[rank*8+file] == p.swapcase():
                contacts.add((i, rank*8+file) if p == 'P' else (rank*8+file, i))
    return {'material': material, 'files': files, 'contacts': sorted(contacts),
            'open_files': [f for f in range(8) if not files['P'][f]+files['p'][f]],
            'bishop_targets': {p: sum(x.empty_targets+x.enemy_targets for x in bishops
                                      if board[x.square] == p) for p in ('B', 'b')}}


def transition(before, after):
    a, b = snapshot(before), snapshot(after)
    x, y = set(a['contacts']), set(b['contacts'])
    return {'inventory_delta': {p: b['material'][p]-a['material'][p] for p in a['material']},
            'contacts_added': sorted(y-x), 'contacts_removed': sorted(x-y),
            'opened_files': sorted(set(b['open_files'])-set(a['open_files'])),
            'closed_files': sorted(set(a['open_files'])-set(b['open_files'])),
            'pawn_file_delta': {p: [j-i for i,j in zip(a['files'][p], b['files'][p])]
                                for p in ('P', 'p')},
            'bishop_target_delta': {p: b['bishop_targets'][p]-a['bishop_targets'][p]
                                    for p in ('B', 'b')}}
