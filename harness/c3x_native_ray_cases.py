"""Convert sealed native study receipts into move-set hypothesis examples.
No chess search or learner claims. Unknown-turn witnesses are not negatives.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

HYPOTHESES = ('all_immobile', 'absolute_immobile', 'absolute_knight_immobile',
              'pseudo_unfiltered', 'absolute_ray_filter')


def segment(attacker, rear):
    def xy(s):
        if len(s) != 2 or s[0] not in 'abcdefgh' or s[1] not in '12345678':
            raise ValueError('invalid square')
        return ord(s[0])-97, int(s[1])-1
    a, r = xy(attacker), xy(rear)
    dx, dy = r[0]-a[0], r[1]-a[1]
    if (not dx and not dy) or (dx and dy and abs(dx) != abs(dy)):
        raise ValueError('invalid ray')
    n = max(abs(dx), abs(dy))
    return {chr(97+a[0]+i*(dx//n))+str(1+a[1]+i*(dy//n)) for i in range(n)}


def extract(data):
    reports = [(r['report'], r['report']['history'] if r['report']['history_supplied'] else None)
               for r in data['records']]
    reports += [(r, r['history']) for r in data['comparisons']]
    reports += [(r['detail'], r['history']) for r in data['game']['lessons']]
    reports.append((data['fiber_case'], data['fiber_case']['history']))
    unique, duplicates = {}, 0
    for report, history in reports:
        for c in report['candidates']:
            for w in c['strategic_digest']['ray_fibers']['created']:
                key = json.dumps([report['fen'], history, c['uci'],
                                  w['squares'], w['pieces']], separators=(',', ':'))
                if key in unique:
                    if unique[key] != w:
                        raise ValueError('conflicting duplicate')
                    duplicates += 1
                else:
                    unique[key] = w
    cases, unknown, continuity, capture_cases = [], [], [], []
    for key, w in sorted(unique.items()):
        fen, history, move, squares, pieces = json.loads(key)
        a, f, r = squares
        geom, p = w['geometry'], w['legal']
        ident = hashlib.sha256(key.encode()).hexdigest()
        meta = dict(id=ident, fen=fen, history=history, move=move, squares=squares,
                    pieces=pieces, labels=geom['labels'])
        if p is None:
            unknown.append(meta)
            continue
        if not geom['victim_to_move']:
            raise ValueError('wrong turn partition')
        pseudo, actual = set(p['front_pseudo']), set(p['front_legal'])
        rows = p['rows']
        if (len(rows) != p['legal_replies'] or len({x['reply'] for x in rows}) != len(rows)
            or actual != {x['reply'] for x in rows if x['front_move']}
            or not actual <= pseudo or any(u[:2] != f for u in pseudo)
            or dict(Counter(x['status'] for x in rows)) != p['counts']
            or dict(Counter(x['status'] for x in rows if x['front_move'])) != p['front_counts']):
            raise ValueError('invalid legal partition')
        absolute = 'absolute_pin' in geom['labels']
        ray = segment(a, r)
        if f not in ray or f == a:
            raise ValueError('front outside ray')
        filtered = {u for u in pseudo if u[2:4] in ray} if absolute else pseudo
        guesses = [set(), set() if absolute else pseudo,
                   set() if absolute and pieces[1].lower() == 'n' else pseudo,
                   pseudo, filtered]
        encode = lambda v: json.dumps(sorted(v), separators=(',', ':'))
        cases.append(dict(**meta, predictions=[encode(v) for v in guesses], actual=encode(actual),
                          pseudo=sorted(pseudo), legal=sorted(actual)))
        if not absolute:
            for row in rows:
                if not row['front_move']:
                    continue
                u, status = row['reply'], row['status']
                if status not in {'ATTACKER_REMOVED', 'REAR_MOVED_OR_REMOVED', 'TERMINAL',
                                  'REAR_NOT_ATTACKED', 'REAR_CAPTURE_LEGAL',
                                  'REAR_ATTACK_NOT_LEGAL_CAPTURE'}:
                    raise ValueError('unexpected capture status')
                actual_capture = (None if status in {'REAR_MOVED_OR_REMOVED', 'TERMINAL'}
                                  else status == 'REAR_CAPTURE_LEGAL')
                capture_cases.append(dict(case=ident, fen=fen, candidate=move, reply=u,
                                          squares=squares, status=status,
                                          geometric_open=u[2:4] not in ray,
                                          legal_capture=actual_capture))
        if absolute:
            for row in rows:
                if not row['front_move']:
                    continue
                u = row['reply']
                dest = u[2:4]
                relation = ('ATTACKER_CAPTURED' if dest == a else
                            'SHIFTED_BLOCKER_ON_RAY' if dest in ray else 'OUTSIDE_ORIGINAL_RAY')
                continuity.append(dict(case=ident, fen=fen, candidate=move, reply=u,
                                       squares=squares, original_status=row['status'],
                                       geometric_transition=relation))
    exact = {h: sum(c['predictions'][i] == c['actual'] for c in cases)
             for i, h in enumerate(HYPOTHESES)}
    return dict(hypotheses=list(HYPOTHESES), cases=cases, unknown=unknown,
                duplicate_rows=duplicates, exact_move_set_matches=exact, continuity=continuity,
                capture_cases=capture_cases,
                scope='Archived native legal-response receipts, created rays only; no fresh search or learning effect.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    digest = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if digest != args.sha256:
        raise ValueError('archive digest mismatch')
    with ZipFile(args.archive) as z:
        data = json.loads(z.read('study-acceptance.json'))
    print(json.dumps(dict(archive_sha256=digest, **extract(data)), indent=2))


if __name__ == '__main__':
    main()
