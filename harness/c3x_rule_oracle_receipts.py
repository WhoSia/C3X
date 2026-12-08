"""Independent oracle regression against fixed source receipts and authored exceptions."""
import json
import hashlib
import sys
from zipfile import ZipFile
from c3x_rule_oracle import *

assert [perft(Board.parse(START), d) for d in range(1, 4)] == [20, 400, 8902]
for fen, u, expected, predicted in [
    ('7k/8/8/r4pPK/8/8/8/8 w - f6 0 2', 'g5f6', False, True),
    ('k7/8/8/3pP3/4K3/8/8/8 w - d6 0 2', 'e5d6', True, False),
    ('4r2k/8/8/8/1b6/N7/8/4K3 w - - 0 1', 'a3b5', False, False),
]:
    b = Board.parse(fen)
    m = parse_move(u)
    f, t, _ = m
    ps = pins(b)
    assert m in set(pseudo(b))
    assert (m in legal(b)) == expected
    assert ((f not in ps or t in ps[f]) and t in evasion_mask(b)) == predicted

p = sys.argv[1]
assert hashlib.sha256(open(p, 'rb').read()).hexdigest() == '040a039963bed5969df1590bd90132cd51aa933efb31fc50fb51907d4178608e'
with ZipFile(p) as z:
    a = json.loads(z.read('study-acceptance.json'))
reports = [r['report'] for r in a['records']] + a['comparisons'] + [r['detail'] for r in a['game']['lessons']] + [a['fiber_case']]
seen = set()
n = 0
for rep in reports:
    b = Board.parse(rep['fen'])
    L = set(legal(b))
    for c in rep['candidates']:
        m = parse_move(c['uci'])
        assert m in L
        child = push(b, m)
        for w in c['strategic_digest']['ray_fibers']['created']:
            key = (rep['fen'], c['uci'], tuple(w['squares']), tuple(w['pieces']))
            p = w['legal']
            if key in seen or p is None:
                continue
            seen.add(key)
            f = idx(w['squares'][1])
            actual = {uci(x) for x in legal(child)}
            pseudo_front = {uci(x) for x in pseudo(child) if x[0] == f}
            legal_front = {u for u in actual if u[:2] == w['squares'][1]}
            assert actual == {x['reply'] for x in p['rows']}
            assert pseudo_front == set(p['front_pseudo'])
            assert legal_front == set(p['front_legal'])
            n += 1
assert n == 7
print(json.dumps({'standard_perft': [20,400,8902], 'authored_cases':3, 'archived_exact_sets':n}))
