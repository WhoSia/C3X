"""Complete one-ply reply-set contrast and bounded Korean study narration.
The geometry is factual; neither a move-count nor a shortlist is a search verdict.
"""
import re

MOVE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?\Z')
NAMES = dict(p='폰', n='나이트', b='비숍', r='룩', q='퀸', k='킹')


def require(ok, label):
    if not ok:
        raise ValueError(label)


def pieces(fen):
    f = fen.split()
    require(len(f) == 6 and f[1] in ('w','b'), 'REPLY_FEN')
    ranks = f[0].split('/')
    require(len(ranks) == 8, 'REPLY_RANKS')
    out = {}
    for y, rank in enumerate(reversed(ranks), 1):
        cells = ''.join('.'*int(p) if p in '12345678' else p for p in rank)
        require(len(cells) == 8 and set(cells) <= set('.PNBRQKpnbrqk'), 'REPLY_CELLS')
        out.update({'abcdefgh'[x]+str(y): p for x,p in enumerate(cells) if p != '.'})
    return out, f[1] == 'w'


def compare(fen, pair, replies, first_replies=(None,None)):
    """Pure comparison; callers must supply actual legal replies, not pseudo-moves."""
    root, white = pieces(fen)
    require(len(pair)==2 and len(set(pair))==2 and all(MOVE.fullmatch(u) and u[:2] in root and root[u[:2]].isupper()==white for u in pair), 'REPLY_PAIR')
    require(len(replies)==len(first_replies)==2, 'REPLY_ARITY')
    sets=[]
    for moves, first in zip(replies, first_replies):
        s=set(moves)
        require(len(s)==len(moves) and all(MOVE.fullmatch(u) and u[:2] in root and root[u[:2]].isupper()!=white for u in s), 'REPLY_ACTORS')
        require(first is None or first in s, 'REPLY_PV')
        sets.append(s)
    a,b=sets; ao,bo=a-b,b-a; actors=[]
    for square in sorted({u[:2] for u in a|b}):
        x,y={u for u in a if u[:2]==square},{u for u in b if u[:2]==square}
        if x!=y:
            actors.append(dict(square=square,piece=root[square],a=len(x),b=len(y),a_only=sorted(x-y),b_only=sorted(y-x)))
    gap=len(a)-len(b); churn=len(ao)+len(bo)
    actor_l1=sum(abs(r['a']-r['b']) for r in actors)
    type_delta={p:sum(r['a']-r['b'] for r in actors if r['piece'].lower()==p) for p in NAMES}
    type_l1=sum(map(abs,type_delta.values()))
    require(sum(type_delta.values())==gap and abs(gap)<=type_l1<=actor_l1<=churn,'REPLY_CONSERVATION')
    return dict(pair=list(pair),counts=[len(a),len(b)],reply_gap=gap,churn=churn,
        common=sorted(a&b),a_only=sorted(ao),b_only=sorted(bo),actors=actors,type_delta=type_delta,
        parts=dict(net=abs(gap),between_types=type_l1-abs(gap),between_actors=actor_l1-type_l1,within_actor=churn-actor_l1),
        first_reply=[dict(uci=u,exclusive=u in ex if u else None) for u,ex in zip(first_replies,(ao,bo))],
        scope='complete supplied legal reply sets; no ranking or causal claim')


def from_board(board,pair,first_replies=(None,None)):
    """Use the shared application's board; no extra engine calls."""
    replies=[]
    for u in pair:
        move=board.parse_uci(u)
        require(move in board.legal_moves,'REPLY_ILLEGAL_CANDIDATE')
        child=board.copy(stack=True);child.push(move)
        replies.append([m.uci() for m in child.legal_moves])
    return compare(board.fen(en_passant='fen'),pair,replies,first_replies)


def from_archive(report):
    facts=report['chess']['candidates']; observed=report['search']['observed']
    first=[(s.get('pv_uci') or [None])[0] for s in observed]
    p=compare(report['fen'],report['pair'],[f['replies'] for f in facts],first)
    require(p['counts']==[f['reply_count'] for f in facts] and p['a_only']==report['chess']['a_only'] and p['b_only']==report['chess']['b_only'],'REPLY_ARCHIVE_CONTRACT')
    return p


def narration(p, limit=3):
    require(type(limit) is int and 0<=limit<=16,'REPLY_DISPLAY_LIMIT')
    a,b=p['counts']; lines=[f"A 이후 합법 응수 {a}개, B 이후 {b}개. 공통 {len(p['common'])}개, A에서만 {len(p['a_only'])}개, B에서만 {len(p['b_only'])}개입니다."]
    if a==b and p['churn']:
        lines.append('응수 개수는 같지만 실제 선택지는 다릅니다.')
    order=sorted(p['actors'],key=lambda r:(-len(r['a_only'])-len(r['b_only']),r['square']))
    for r in order[:limit]:
        lines.append(f"{r['square']}의 상대 {NAMES[r['piece'].lower()]}: A에서만 {', '.join(r['a_only']) or '없음'} / B에서만 {', '.join(r['b_only']) or '없음'}.")
    for label, v in zip(('A','B'),p['first_reply']):
        if v['uci']:
            lines.append(f"{label}의 기록된 대표 첫 응수 {v['uci']}는 "+('그 후보에서만 합법입니다.' if v['exclusive'] else '양쪽 후보에서 모두 합법입니다.'))
    remaining=order[limit:]
    if remaining:lines.append(f"나머지 {len(remaining)}개 기물의 차이도 구조화 자료에 보존되어 있습니다.")
    lines.append('선택지의 많고 적음만으로 수의 우열이나 엔진의 선택 원인을 결정할 수 없습니다.')
    return dict(text='\n'.join(lines),displayed_actor_squares=[r['square'] for r in order[:limit]],omitted_actors=len(remaining),omitted_changes=sum(len(r['a_only'])+len(r['b_only']) for r in remaining))


def lesson(report):
    """Transform the existing pinned evidence brief into a self-contained study card."""
    p=from_archive(report); n=narration(p); gap=report['search']['delta_mover_cp']
    if gap is None:
        verdict='같은 보고 깊이의 유한 CP 비교가 없어 수의 우열 판단을 보류합니다.'
    elif gap==0:
        verdict='기록된 동일 깊이의 유한 탐색에서 두 후보의 CP가 같습니다.'
    else:
        verdict=f"기록된 동일 깊이의 유한 탐색은 {'A' if gap>0 else 'B'} 쪽이 {abs(gap)} cp 높았습니다. 전체 합법수의 최선이나 인과관계의 증명은 아닙니다."
    neural=report['neural']; static='정적 신경망 자료가 없습니다.'
    if neural['status']=='ARCHIVED_EXACT_ARITHMETIC':
        static=f"착수자 기준 A-B 원시 positional 차이 {neural['positional_raw_x2']/2:+g}, PSQT 차이 {neural['psqt_raw_x2']/2:+g}. CP가 아니며 실제 최종 평가의 단순 합도 아닙니다."
    if report['proxy_relation']=='DISAGREEMENT':
        static+=' 원시 출력 단순 합과 기록된 탐색의 선호 방향이 반대입니다.'
    return dict(schema='c3x-archived-lesson-v1',case=report['case'],fen=report['fen'],pair=report['pair'],
        evidence=report,reply_structure=p,display=n,search_summary=verdict,neural_summary=static,
        learner_markdown=f"## 두 후보 비교: {p['pair'][0]} / {p['pair'][1]}\n\n{verdict}\n\n### 체스판의 실제 선택지\n{n['text']}\n\n### 신경망 관측\n{static}\n\n체스판의 변화와 신경망 내부 계산, 탐색 판단은 각각 관측된 사실입니다. 이 자료만으로 어느 변화가 엔진 선택을 일으켰는지는 확정하지 않습니다.",
        practice=dict(question='두 후보 이후 상대에게 공통으로 가능한 응수와 한쪽에서만 가능한 응수를 구분해 보세요.',answer=dict(common=p['common'],a_only=p['a_only'],b_only=p['b_only'])),
        scope='archived study, no new search, no learner validation')
