"""Controlled castling-rights contrast, with independent replay and optional imported search.
No engine version is inferred from a supplied observation. No engine starts here.
"""
import re

RIGHTS = 'KQkq'
MOVE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?\Z')
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


def require(ok, label):
    if not ok:
        raise ValueError(label)


def world_fens(fen, rights_a, rights_b):
    f = fen.split()
    require(len(f)==6, 'STATE_FEN')
    def make(rights):
        require(isinstance(rights,str) and (rights=='-' or rights and rights==''.join(c for c in RIGHTS if c in rights)), 'STATE_RIGHTS')
        return ' '.join(f[:2]+[rights]+f[3:])
    a,b=make(rights_a),make(rights_b)
    require(a!=b,'STATE_IDENTICAL')
    return a,b


def replay_chess(fen, line):
    # Same board library as the production analysis application.
    import chess
    b=chess.Board(fen)
    require(b.is_valid() and b.fen(en_passant='fen').split()[2]==fen.split()[2], 'STATE_INVALID_RIGHTS_OR_BOARD')
    frames=[]
    for i in range(len(line)+1):
        legal=sorted(m.uci() for m in b.legal_moves)
        frames.append(dict(fen=b.fen(en_passant='fen'), legal=legal,
                           castles=sorted(m.uci() for m in b.legal_moves if b.is_castling(m))))
        if i==len(line) or line[i] not in legal:break
        b.push_uci(line[i])
    return frames


def delta(a,b):
    x,y=set(a['legal']),set(b['legal'])
    return dict(common=len(x&y),a_only=sorted(x-y),b_only=sorted(y-x),counts=[len(x),len(y)],castles=[a['castles'],b['castles']],rights=[a['fen'].split()[2],b['fen'].split()[2]])


def observed_matrix(observed, fens, candidates, replay):
    if observed is None:return dict(status='NO_SEARCH_OBSERVATIONS')
    require(isinstance(observed,dict) and set(observed)=={'engine','worlds'},'STATE_OBSERVATIONS')
    eng=observed['engine']; require(isinstance(eng,str) and 0<len(eng)<=200,'STATE_ENGINE_LABEL')
    worlds=observed['worlds']; require(isinstance(worlds,list) and len(worlds)==2,'STATE_WORLDS')
    scores=[]; rows=[]; comparable=True; depths=[]
    for f,w in zip(fens,worlds):
        require(isinstance(w,dict) and set(w)=={'fen','forced'} and w['fen']==f,'STATE_OBSERVATION_FEN')
        forced=w['forced'];require(isinstance(forced,list) and len(forced)==2,'STATE_FORCED')
        out=[]
        for c,r in zip(candidates,forced):
            require(isinstance(r,dict) and set(r)=={'move','cp','depth','nodes','bound','pv'} and r['move']==c,'STATE_OBSERVATION_MOVE')
            require(type(r['cp']) is int and abs(r['cp'])<=1000000 and type(r['depth']) is int and 1<=r['depth']<=256 and type(r['nodes']) is int and r['nodes']>=1 and r['bound'] in ('none','lower','upper','both'),'STATE_OBSERVATION_SCORE')
            pv=r['pv'];require(isinstance(pv,list) and 1<=len(pv)<=128 and pv[0]==c and all(isinstance(u,str) and MOVE.fullmatch(u) for u in pv),'STATE_OBSERVATION_PV')
            require(len(replay(f,pv))==len(pv)+1,'STATE_OBSERVATION_ILLEGAL_PV')
            depths.append(r['depth']);comparable &= r['bound']=='none';out.append(dict(r))
        scores.append([r['cp'] for r in out]);rows.append(out)
    comparable &= len(set(depths))==1
    if not comparable:return dict(status='HOLD_INCOMPARABLE',engine_label=eng,observations=rows,scope='user-imported root mover CP; no engine identity verified')
    gaps=[s[0]-s[1] for s in scores]
    return dict(status='IMPORTED_EQUAL_DEPTH_CP',engine_label=eng,observations=rows,depth=depths[0],candidate_gap_cp=gaps,
                difference_of_differences_cp=gaps[0]-gaps[1],strict_preference_reversal=gaps[0]*gaps[1]<0,
                scope='user-imported root mover CP, separate forced searches; not a verified engine run, equal depth does not imply equal effort or exact value')


def analyze(fen, rights_a, rights_b, lines, candidates, observed=None, *, replay=replay_chess):
    fens=world_fens(fen,rights_a,rights_b)
    require(isinstance(lines,list) and len(lines)<=12 and all(isinstance(l,list) and len(l)<=32 and all(isinstance(u,str) and MOVE.fullmatch(u) for u in l) for l in lines),'STATE_LINES')
    require(isinstance(candidates,list) and len(candidates)==2 and len(set(candidates))==2 and all(isinstance(u,str) and MOVE.fullmatch(u) for u in candidates),'STATE_CANDIDATES')
    roots=[replay(f,[])[0] for f in fens]
    require(all(c in r['legal'] for r in roots for c in candidates),'STATE_COMMON_CANDIDATES')
    result=observed_matrix(observed,fens,candidates,replay)
    # Compare imported principal variations across both worlds automatically.
    scenarios=[(seq,dict(kind="user_line")) for seq in lines]
    for wi,rows in enumerate(result.get("observations",[])):
        for ci,row in enumerate(rows):
            scenarios.append((row["pv"],dict(kind="imported_pv",source_world=wi,candidate_index=ci)))
    paths=[]
    for seq,source in scenarios:
        a,b=[replay(f,seq) for f in fens]; frames=[]
        for i,(x,y) in enumerate(zip(a,b)):
            d=delta(x,y);d.update(ply=i,after=seq[:i],fen_a=x['fen'],fen_b=y['fen']);frames.append(d)
        first=next((d['ply'] for d in frames if d['a_only'] or d['b_only']),None)
        paths.append(dict(line=seq,source=source,legal_prefix_plies=[len(a)-1,len(b)-1],first_legal_set_divergence_ply=first,frames=frames,
                          first_blocked_move=[seq[len(z)-1] if len(z)-1<len(seq) else None for z in (a,b)]))
    # Narrative gives concrete witnesses without conflating them with engine causality.
    text=[f'기물 배치와 착수 차례는 동일하며 캐슬링 권리만 {rights_a} / {rights_b}로 변경했습니다.']
    root=delta(*roots)
    text.append(f'현재 합법수는 {root["counts"][0]}/{root["counts"][1]}개, 공통 {root["common"]}개입니다.')
    for p in paths:
        j=p['first_legal_set_divergence_ply']
        if j is None:text.append('공통 수순 '+(' '.join(p['line']) or '(시작)')+'에서 합법수 차이가 관측되지 않았습니다.')
        else:
            d=p['frames'][j];text.append(f"{' '.join(d['after']) or '(시작)'} 이후: A에서만 {', '.join(d['a_only']) or '없음'}, B에서만 {', '.join(d['b_only']) or '없음'}.")
    if result['status']=='IMPORTED_EQUAL_DEPTH_CP':text.append(f"입력된 깊이 {result['depth']} 관측의 후보 A-B 차이는 두 세계에서 {result['candidate_gap_cp']} cp, 교차 차이는 {result['difference_of_differences_cp']:+d} cp입니다.")
    else:text.append('비교 가능한 엔진 점수가 없으므로 후보 순위의 변화는 확정하지 않습니다.')
    text.append('후보 경로에서 캐슬링 선택지가 생기거나 사라지는 시점은 직접 관측입니다. 중앙 개방의 비용, 킹 안전, 퀸사이드 폰 확장의 가치는 별도의 탐색과 공통 후보 강제 비교로 검증할 가설입니다.')
    return dict(schema='c3x-state-contrast-v1',fens=list(fens),candidates=candidates,root=root,paths=paths,search=result,
                explanation='\n'.join(text),scope='synthetic FEN roots; orthodox move rules with initial rights edited; no historical repetition or source-engine causality')
