#!/usr/bin/env python3
"""C3X 0.30/P1: a REAL learner-facing two-move contrastive explainer.

Original question: C3X 1.md (2026-08-14), held in Google Drive.
The output is a rule-grounded, search-backed educational report: NOT
proof of the physical cause of Stockfish's own original root decision.

Prior-art donors (original owned Drive):
Cui et al. (2026), response-contingent strategy communication;
Hebbar et al. (2026) ACT-Eval, atomic chess fact verification;
Parfenova (2026), verbal explanation target leakage caveats.

Inputs: any valid nonterminal FEN, and TWO explicitly legal UCI moves.
This first product vertical intentionally has no LLM or Maia assumptions.
It deliberately suppresses shared attributes and tells the learner
what evidence DOES and does not distinguish the two actions.

Root values use forced root analysis with the SAME engine at depths
8 and 10; downstream scores use SAME engine (depth 8), not an independent
referee. Child opponent replies are engine-ranked MultiPV top-k, not
all replies. Never call downstream reply set 'worst-case over all'.
"""
import argparse
import hashlib
import json
from pathlib import Path

import chess
import chess.engine
from c3x_engine_lines import LastLineBounds
from c3x_depth_stability import assess, depth_profile

ENGINE_GIT_COMMIT="68e1e9b3811e16cad014b590d7443b9063b3eb52"
SOURCE_PRIMARY_DRIVE="https://drive.google.com/file/d/1zbNnM9shiG-IU-oFCbgB3Z5oMeKlZyNf/view"
ACT_EVAL_PRIMARY_DRIVE="https://drive.google.com/file/d/1BOHr8mZzY6vp14PBr2MrAiJH9vJDQStA/view"

SCHEMA="c3x030-p1-actual-chess-educational-contrastive-explainer-v1"
ROOT_DEPTHS=(8,10)
REPLY_DEPTH=8
REPLIES_K=3


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


NNUE_SHA256="5af11540bbfefcb54e38c5dd000cab4b469dfa7599a1d55be5d2722c20a8929b"

def evaluation_profile(mode="classical", nnue_file=None, *, threads=1, hash_mib=16):
    """Explicit local profile. Never fall back to another evaluation mode."""
    if mode not in ("classical","nnue","engine-default"):
        raise ValueError("C3X_BAD_EVALUATION_MODE")
    if mode=="engine-default":
        if nnue_file is not None:
            raise ValueError("C3X_NNUE_FILE_WITH_ENGINE_DEFAULT")
        if type(threads) is not int or not 1<=threads<=128:
            raise ValueError("C3X_BAD_THREADS")
        if type(hash_mib) is not int or not 16<=hash_mib<=8192:
            raise ValueError("C3X_BAD_HASH_MIB")
        return {"mode":mode,"nnue_path":None,"nnue_sha256":None,
                "threads":threads,"hash_mib":hash_mib}
    if threads!=1 or hash_mib!=16:
        raise ValueError("C3X_LEGACY_PROFILE_FIXED_RESOURCES")
    if mode=="classical":
        if nnue_file is not None:
            raise ValueError("C3X_NNUE_FILE_WITH_CLASSICAL")
        return {"mode":mode,"nnue_path":None,"nnue_sha256":None}
    if nnue_file is None:
        raise ValueError("C3X_NNUE_FILE_REQUIRED")
    net=Path(nnue_file).expanduser().resolve()
    if not net.is_file() or sha(net)!=NNUE_SHA256:
        raise ValueError("C3X_NNUE_IDENTITY_MISMATCH")
    return {"mode":mode,"nnue_path":str(net),"nnue_sha256":NNUE_SHA256}


def _option_default(engine, name):
    option=engine.options.get(name)
    return None if option is None else getattr(option,"default",None)


def configure_engine(engine, binary, profile):
    if "stockfish" not in engine.id.get("name","").lower():
        raise ValueError("C3X_PRODUCT_HOLD_WRONG_ENGINE")
    if profile["mode"]=="engine-default":
        required={"Threads","Hash"}
        if not required.issubset(engine.options):
            raise ValueError("C3X_PRODUCT_HOLD_WRONG_ENGINE")
        opts={"Threads":profile["threads"],"Hash":profile["hash_mib"]}
        # python-chess sets MultiPV, UCI_Chess960 and Ponder for each search
        # (defaults 1/False/False) and refuses them in configure().
        for name,value in (("UCI_ShowWDL",True),("UCI_LimitStrength",False),("Skill Level",20)):
            if name in engine.options:
                opts[name]=value
        engine.configure(opts)
        eval_default_raw=_option_default(engine,"EvalFile")
        eval_default=(Path(eval_default_raw).name if isinstance(eval_default_raw,str)
                      and Path(eval_default_raw).is_absolute() else eval_default_raw)
        use_nnue_default=_option_default(engine,"Use NNUE")
        resolved=None;network_hash=None;network_status="NO_EVALFILE_OPTION"
        if isinstance(eval_default_raw,str) and eval_default_raw.strip():
            candidate=Path(eval_default_raw).expanduser()
            if candidate.is_absolute():
                candidates=[(candidate,"HASHED_ABSOLUTE_OPTION_TARGET_CANDIDATE")]
            else:
                candidates=[(Path.cwd()/candidate,"HASHED_CWD_OPTION_TARGET_CANDIDATE"),
                            (Path(binary).expanduser().resolve().parent/candidate,
                             "HASHED_BINARY_DIR_CANDIDATE_NOT_ATTESTED")]
            found=next(((p,status) for p,status in candidates if p.is_file()),None)
            if found is not None:
                candidate,network_status=found
                candidate=candidate.resolve();resolved=candidate.name;network_hash=sha(candidate)
            else:
                network_status="DEFAULT_FILE_NOT_FOUND"
        elif "EvalFile" in engine.options:
            network_status="EMPTY_OR_NONPATH_DEFAULT"
        return {"evaluation_mode":profile["mode"],"engine_name":engine.id.get("name"),
                "engine_author":engine.id.get("author"),"engine_binary_sha256":sha(binary),
                "nnue_sha256":network_hash,"nnue_file_option_default":eval_default,
                "nnue_file_resolved":resolved,"nnue_identity_status":network_status,
                "use_nnue_option_default":use_nnue_default,
                "threads":profile["threads"],"hash_mib":profile["hash_mib"],
                "multipv":1 if "MultiPV" in engine.options else None,
                "uci_chess960":False if "UCI_Chess960" in engine.options else None,
                "uci_show_wdl":True if "UCI_ShowWDL" in engine.options else None,
                "uci_limit_strength":False if "UCI_LimitStrength" in engine.options else None,
                "skill_level":20 if "Skill Level" in engine.options else None,
                "ponder":False if "Ponder" in engine.options else None,
                "source_build_verified_by_this_call":False,
                "scope":"engine default evaluation retained; binary hash and exposed default options recorded; default EvalFile target bytes are hashed as a candidate; this does not prove which file the engine loaded"}
    required={"Use NNUE","Threads","Hash"}
    if profile["mode"]=="nnue":
        required.add("EvalFile")
    if not required.issubset(engine.options):
        raise ValueError("C3X_PRODUCT_HOLD_WRONG_ENGINE")
    opts={"Use NNUE":profile["mode"]=="nnue","Threads":1,"Hash":16}
    if opts["Use NNUE"]:
        if sha(profile["nnue_path"])!=NNUE_SHA256:
            raise ValueError("C3X_NNUE_IDENTITY_MISMATCH")
        opts["EvalFile"]=profile["nnue_path"]
    engine.configure(opts)
    return {"evaluation_mode":profile["mode"],"engine_name":engine.id.get("name"),
            "engine_binary_sha256":sha(binary),"nnue_sha256":profile["nnue_sha256"],
            "threads":1,"hash_mib":16,"source_commit_reference":ENGINE_GIT_COMMIT,
            "source_build_verified_by_this_call":False,
            "scope":"requested UCI options and local file identity; not an attestation of arbitrary binary source"}


def board_from_history(fen, history=None):
    """Replay supplied standard-start UCI history; fail closed on FEN drift.

    Missing history remains explicitly unknown, never reconstructed from FEN.
    No null moves or moves after automatic game termination are accepted.
    """
    try:
        expected=chess.Board(fen)
    except (TypeError,ValueError) as err:
        raise ValueError("C3X_PRODUCT_HOLD_BAD_FEN_OR_UCI") from err
    if history is None:
        return expected
    if not isinstance(history,(list,tuple)) or len(history)>400:
        raise ValueError("C3X_PRODUCT_HOLD_BAD_HISTORY_LENGTH")
    board=chess.Board()
    for token in history:
        try:
            move=chess.Move.from_uci(token)
        except (TypeError,ValueError) as err:
            raise ValueError("C3X_PRODUCT_HOLD_BAD_HISTORY_MOVE") from err
        if board.is_game_over(claim_draw=False) or move not in board.legal_moves:
            raise ValueError("C3X_PRODUCT_HOLD_ILLEGAL_HISTORY_MOVE")
        board.push(move)
    # Normalize equivalent en-passant representations; all other FEN fields
    # including halfmove/fullmove counters must match.
    if board.fen(en_passant="legal")!=expected.fen(en_passant="legal"):
        raise ValueError("C3X_PRODUCT_HOLD_HISTORY_FEN_MISMATCH")
    return board


def verify_board_and_pair(fen, first, second):
    try:
        # A Board carries repetition history that FEN alone cannot encode.
        board=fen.copy(stack=True) if isinstance(fen,chess.Board) else chess.Board(fen)
        aa=chess.Move.from_uci(first)
        bb=chess.Move.from_uci(second)
    except (TypeError,ValueError) as err:
        raise ValueError("C3X_PRODUCT_HOLD_BAD_FEN_OR_UCI") from err
    if not board.is_valid() or board.is_game_over(claim_draw=False):
        raise ValueError("C3X_PRODUCT_HOLD_INVALID_OR_TERMINAL_POSITION")
    if aa==bb or aa not in board.legal_moves or bb not in board.legal_moves:
        raise ValueError("C3X_PRODUCT_HOLD_TWO_DISTINCT_LEGAL_CANDIDATES")
    return board,aa,bb


def measured_features(board, move):
    if move not in board.legal_moves:
        raise ValueError("C3X_PRODUCT_HOLD_NOT_LEGAL_FOR_FEATURES")
    before=board.copy(stack=True)
    original_mover=before.turn
    captured=before.is_capture(move)
    checked=before.gives_check(move)
    san=before.san(move)
    mover_piece=before.piece_at(move.from_square)
    if mover_piece is None:
        raise ValueError("C3X_PRODUCT_HOLD_MISSING_MOVER_PIECE")
    after=board.copy(stack=True)
    after.push(move)
    # Immediately after a root move, it is opponent's turn. These are
    # exact legal counts, NOT a heuristic assertion about long-term strategy.
    replies=after.legal_moves.count() if not after.is_game_over(claim_draw=False) else 0
    score={
        "uci":move.uci(),
        "san":san,
        "moving_piece":mover_piece.symbol().upper(),
        "is_capture":captured,
        "gives_check":checked,
        "is_promotion":move.promotion is not None,
        "opponent_immediate_legal_replies":replies,
        "opponent_in_check_after_move":after.is_check(),
        "threefold_position_after_move":after.is_repetition(3),
        "opponent_turn_after_move": "white" if after.turn else "black",
        "original_mover":"white" if original_mover else "black"
    }
    if checked!=score["opponent_in_check_after_move"]:
        raise ValueError("C3X_PRODUCT_HOLD_CHECK_FACT_DRIFT")
    return score


def engine_score(info,board,origin_turn,requested_depth):
    if (type(info.get("depth")) is not int or info["depth"]<requested_depth
        or type(info.get("nodes")) is not int or info["nodes"]<=0
        or info.get("score") is None):
        raise ValueError("C3X_PRODUCT_HOLD_INCOMPLETE_REAL_ENGINE")
    pov=info["score"].pov(origin_turn)
    return {
        "mover_cp_or_null_if_mate":pov.score(),
        "mover_mate_plies_or_null":pov.mate() if pov.is_mate() else None,
        "bound":("both" if info.get("lowerbound") and info.get("upperbound") else
                 "lower" if info.get("lowerbound") else "upper" if info.get("upperbound") else "none"),
        "depth":info["depth"],
        "nodes":info["nodes"],
        "pv_uci":[m.uci() for m in info.get("pv",[])[:8]],
    }


def root_analysis(board,move,engine,depth):
    result=engine.analyse(board,chess.engine.Limit(depth=depth),
                          root_moves=[move],game=object(),info=chess.engine.INFO_ALL)
    rec=engine_score(result,board,board.turn,depth)
    if not result.get("pv") or result["pv"][0]!=move:
        raise ValueError("C3X_PRODUCT_HOLD_FORCED_ROOT_PV_DRIFT")
    return rec


def ranked_replies_and_own_responses(board,move,engine):
    child=board.copy(stack=True)
    child.push(move)
    if child.is_game_over(claim_draw=False):
        return {"reply_source":"TERMINAL_NO_OPPONENT","reply_lines":[],"opponent_replies_total":0,
                "sampled_reply_count":0}
    n=child.legal_moves.count()
    k=min(REPLIES_K,n)
    infos=engine.analyse(child,chess.engine.Limit(depth=REPLY_DEPTH),
                         multipv=k,game=object(),info=chess.engine.INFO_ALL)
    if isinstance(infos,dict):
        infos=[infos]
    replies=[]
    for info in infos:
        score=engine_score(info,child,board.turn,REPLY_DEPTH)
        pv=info.get("pv")
        if not pv or pv[0] not in child.legal_moves:
            raise ValueError("C3X_PRODUCT_HOLD_BAD_RANKED_OPPONENT_REPLY")
        opponent=pv[0]
        after=child.copy(stack=True)
        san=child.san(opponent)
        after.push(opponent)
        if after.is_game_over(claim_draw=False):
            own_reply=None
            own_depth=None
            own_score=None
        else:
            judge=engine.analyse(after,chess.engine.Limit(depth=REPLY_DEPTH),
                                 game=object(),info=chess.engine.INFO_ALL)
            own_score=engine_score(judge,after,board.turn,REPLY_DEPTH)
            if not judge.get("pv") or judge["pv"][0] not in after.legal_moves:
                raise ValueError("C3X_PRODUCT_HOLD_OWN_FOLLOWUP_MISSING")
            own_reply=judge["pv"][0].uci()
            own_depth=judge["depth"]
        replies.append({
            "opponent_reply_uci":opponent.uci(),
            "opponent_reply_san":san,
            "engine_ranked_reply_candidate_mover_score":score,
            "measured_own_contingent_followup_uci_or_null":own_reply,
            "own_followup_depth_or_null":own_depth,
            "after_opponent_reply_fresh_engine_value":own_score,
        })
    if len(replies)!=k or len({r["opponent_reply_uci"] for r in replies})!=k:
        raise ValueError("C3X_PRODUCT_HOLD_REPLY_COVERAGE_OR_DUPLICATE")
    return {
        "reply_source":"TOP_K_SAME_STOCKFISH_MULTI_PV_NOT_FULL_OPPONENT_UNIVERSE",
        "opponent_replies_total":n,
        "sampled_reply_count":k,
        "reply_lines":replies
    }


def difference_facts(a,b):
    if a["original_mover"]!=b["original_mover"]:
        raise ValueError("C3X_PRODUCT_HOLD_PERSPECTIVE_MISMATCH")
    keys=("moving_piece","is_capture","gives_check","is_promotion",
          "opponent_immediate_legal_replies","threefold_position_after_move")
    different={}
    shared={}
    for key in keys:
        if a[key]==b[key]:
            shared[key]=a[key]
        else:
            different[key]={"candidate_a":a[key],"candidate_b":b[key]}
    return {"different_measured_facts":different,
            "suppressed_shared_measured_facts":shared,
            "shared_features_not_proposed_as_differentiating_reasons":True}


def generate(board,uci_a,uci_b,engine,*,analysis_profile="quick"):
    depths=depth_profile(analysis_profile)
    original,aa,bb=verify_board_and_pair(board,uci_a,uci_b)
    rows=[]
    for move in (aa,bb):
        features=measured_features(original,move)
        root_depths={str(d):root_analysis(original,move,engine,d) for d in depths}
        alternatives=ranked_replies_and_own_responses(original,move,engine)
        rows.append({"move_uci":move.uci(),"facts":features,
                     "forced_root_evaluations":root_depths,
                     "opponent_reply_probe":alternatives})
    d=difference_facts(rows[0]["facts"],rows[1]["facts"])
    stability=assess(rows,analysis_profile)
    gaps=stability["gaps_cp"]
    flip="DEPTH_SIGN_REVERSAL" in stability["reasons"]
    could_be_tie=stability["status"]=="UNRESOLVED"
    return {
        "schema":SCHEMA,"input_fen":original.fen(en_passant="fen"),
        "input_history_scope":("PROVIDED_MOVE_STACK" if original.move_stack else
                               "FEN_ONLY_OR_INITIAL_POSITION"),
        "input_history_ply_count":len(original.move_stack),
        "native_source_stockfish_commit":ENGINE_GIT_COMMIT,
        "score_perspective":"ORIGINAL_ROOT_MOVER",
        "forced_root_depths":list(depths),
        "depth_stability":stability,
        "reply_selection_depth":REPLY_DEPTH,
        "reply_top_k":REPLIES_K,
        "root_candidates":rows,
        "contrastive_measured_facts":d,
        "candidate_A_minus_B_cp_by_depth_or_null":gaps,
        "candidate_preference_sign_flipped_across_depths":flip,
        "small_gap_or_mate_caution":could_be_tie,
        "no_full_reply_worst_case_claim":True,
        "no_independent_judge":True,
        "no_source_search_causal_mediation_claim":True,
        "not_claiming_chesscom_quality_superiority":True,
        "original_question_drive_url":SOURCE_PRIMARY_DRIVE,
        "act_eval_owned_primary_drive_url":ACT_EVAL_PRIMARY_DRIVE,
    }


def make_markdown(report):
    if report.get("schema")!=SCHEMA:
        raise ValueError("C3X_PRODUCT_HOLD_BAD_REPORT")
    a,b=report["root_candidates"]
    lines=[
        "# C3X — 두 후보 수의 차이는 무엇인가?",
        "",
        "이 보고서는 실제 Stockfish 검색과 체스 규칙 검사로 만든 교육용 비교다. "
        "**엔진이 왜 최종 수를 골랐는지의 내부 인과 증명은 아니다.**",
        "",
        f"**후보 A:** {a['facts']['san']} (`{a['move_uci']}`) · "
        f"**후보 B:** {b['facts']['san']} (`{b['move_uci']}`)",
        "",
        "## 1. 두 후보의 엔진 평가 (처음 수를 두는 쪽의 관점)",
        "",
        "| 탐색 깊이 | 후보 A (cp) | 후보 B (cp) | A−B (cp) |",
        "|---|---:|---:|---:|",
    ]
    def display_score(root,depth):
        score=root["forced_root_evaluations"][str(depth)]
        cp=score["mover_cp_or_null_if_mate"]
        val=str(cp) if cp is not None else "mate"
        bound=score.get("bound","none")
        return val if bound=="none" else val+" ("+bound+" bound)"
    for depth in report["forced_root_depths"]:
        av=display_score(a,depth)
        bv=display_score(b,depth)
        diff=report["candidate_A_minus_B_cp_by_depth_or_null"][str(depth)]
        lines.append(f"| {depth} | {av if av is not None else 'mate'} | "
                     f"{bv if bv is not None else 'mate'} | "
                     f"{diff if diff is not None else '미정'} |")
    lines += ["",
        "표의 깊이는 같은 Stockfish의 유한 깊이 탐색 결과다. "
        "두 깊이의 점수 차이를 통계적 신뢰구간으로 해석하지 않는다.",
        "",
        "## 2. 공통 특징을 제외한 실제 차이",
        "",
    ]
    provenance=report.get("engine_provenance")
    if provenance:
        lines.append(f"평가 방식: **{provenance['evaluation_mode']}** · Threads={provenance['threads']} · Hash={provenance['hash_mib']} MiB.")
        lines.append(f"실행 파일 SHA-256: `{provenance['engine_binary_sha256']}`.")
        if provenance["nnue_sha256"]:
            lines.append(f"NNUE SHA-256: `{provenance['nnue_sha256']}`.")
        lines.append("실행 파일 해시는 기록했지만 이 호출에서 소스 빌드의 진위까지 증명하지는 않는다.")
    else:
        lines.append("평가 방식과 실행 파일 출처가 이 보고서에 별도로 확인되지 않았다.")
    history_scope=report.get("input_history_scope","LEGACY_HISTORY_UNSPECIFIED")
    if history_scope=="PROVIDED_MOVE_STACK":
        lines.append(f"제공된 {report['input_history_ply_count']}개 반수 이력을 보존했다. "
                     "이 범위 밖의 과거 국면은 확인할 수 없다.")
    else:
        lines.append("대국 이력이 없거나 명시되지 않아 과거 반복에 의한 무승부 권리를 확정할 수 없다.")
    lines += ["", "동일 국면 세 번째 도달은 무승부 청구와 관련된 사실이며 자동 종료를 뜻하지 않는다.", ""]
    different=report["contrastive_measured_facts"]["different_measured_facts"]
    if different:
        name={
            "moving_piece":"움직인 기물",
            "is_capture":"즉각 포획 여부",
            "gives_check":"즉각 체크 여부",
            "is_promotion":"승격 여부",
            "opponent_immediate_legal_replies":"상대의 즉시 합법 대응 수",
            "threefold_position_after_move":"제공된 이력에서 동일 국면 세 번째 도달"
        }
        for k,v in different.items():
            lines.append(f"- **{name[k]}:** A={v['candidate_a']}, B={v['candidate_b']} "
                         "(체스 규칙에서 직접 확인)")
    else:
        lines.append("이 측정 범위에서는 구별되는 즉각 특징을 확인하지 못했다. "
                     "따라서 근거 없이 전략적 원인을 창작하지 않는다.")
    lines += ["",
        "같은 값으로 측정된 특징은 차별 원인으로 주장하지 않았다. "
        "상대의 합법 대응 수가 적다는 것만으로 해당 수가 더 좋다는 뜻은 아니다.",
        "",
        "## 3. 상대가 다르게 대응한다면? (실제 엔진 탐색)",
        "",
    ]
    for x in (a,b):
        probe=x["opponent_reply_probe"]
        lines.append(f"### {x['facts']['san']} 이후")
        lines.append(f"전체 합법 응수 {probe['opponent_replies_total']}개 중 "
                     f"같은 Stockfish의 depth {REPLY_DEPTH} MultiPV 상위 "
                     f"{probe['sampled_reply_count']}개만 확인했다.")
        if not probe["reply_lines"]:
            lines.append("더 둘 수 없는 종료 국면이다.")
        for reply in probe["reply_lines"]:
            follow=reply["measured_own_contingent_followup_uci_or_null"]
            score=reply["after_opponent_reply_fresh_engine_value"]
            val=("종료 국면" if score is None else
                 ("mate" if score["mover_cp_or_null_if_mate"] is None
                  else str(score["mover_cp_or_null_if_mate"])+" cp"))
            lines.append(f"- 상대 **{reply['opponent_reply_san']}** "
                         f"(`{reply['opponent_reply_uci']}`) → "
                         f"그다음 내 엔진 수: `{follow or '종료'}` · "
                         f"재검색한 가치: **{val}**")
        lines.append("")
    lines += ["## 4. 이 해설을 어디까지 믿을까?", ""]
    stability=report.get("depth_stability")
    if not stability:
        lines.append("**우열 미확정:** 이전 형식의 보고서에는 다깊이 검증 정보가 없다.")
    elif stability["status"]=="UNRESOLVED":
        lines.append("**우열 미확정:** "+", ".join(stability["reasons"])+
                     ". 조건별 계획을 비교하되 승자 이유나 무승부를 확정하지 않는다.")
    else:
        side="A" if stability["status"]=="SAMPLED_A_PREFERENCE" else "B"
        lines.append(f"**측정 깊이 내 후보 {side} 우세:** 모든 측정 깊이에서 같은 방향의 "
                     "20cp 초과 차이가 관측됐다. 독립 심판·전체 수 최적성·미래 깊이의 우위를 보증하지 않는다.")
    if stability and stability["finite_observed_range_cp"] is not None:
        lo,hi=stability["finite_observed_range_cp"]
        lines.append(f"측정한 A−B 범위: [{lo}, {hi}] cp (통계적 신뢰구간 아님).")
    lines += [
        "실험한 상대 응수는 전수조사가 아니며, 따라서 가능한 모든 응수에 대한 "
        "최악값이나 최적 전략의 존재를 입증하지 않는다.",
        "즉각적인 전술·합법 수 차이는 검증 가능하지만, 장기 전략의 인과적 이유는 "
        "독립적인 추가 실험 없이는 단정하지 않는다.",
        "",
        "## 참고 방법",
        "",
        f"- [최초 C3X 질문, 원본 Drive]({SOURCE_PRIMARY_DRIVE})",
        f"- [ACT-Eval 원문, 원본 Drive]({ACT_EVAL_PRIMARY_DRIVE})",
        "- Stockfish16 실제 UCI 검색, 두 깊이의 강제 후보와 "
        "최대 3개 상대 응수에 대한 재검색",
        "",
    ]
    return "\n".join(lines)


def main():
    p=argparse.ArgumentParser()
    for name in ("fen","move-a","move-b","engine","out-json","out-md"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--history",help="Optional space-separated UCI moves from the standard start; must match --fen")
    p.add_argument("--evaluation-mode",choices=("classical","nnue"),default="classical")
    p.add_argument("--nnue-file",help="Exact pinned SF16 NNUE file; required only in nnue mode")
    p.add_argument("--analysis-profile",choices=("quick","audit"),default="quick")
    a=p.parse_args()
    profile=evaluation_profile(a.evaluation_mode,a.nnue_file)
    supplied_history=None if a.history is None else a.history.split()
    board,m1,m2=verify_board_and_pair(board_from_history(a.fen,supplied_history),a.move_a,a.move_b)
    with chess.engine.SimpleEngine.popen_uci(a.engine,timeout=120) as e:
        provenance=configure_engine(e,a.engine,profile)
        data=generate(board,m1.uci(),m2.uci(),LastLineBounds(e),analysis_profile=a.analysis_profile)
    data["engine_provenance"]=provenance
    data["actual_engine_binary_sha256"]=provenance["engine_binary_sha256"]
    dest=Path(a.out_json)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    md=Path(a.out_md)
    md.parent.mkdir(parents=True,exist_ok=True)
    md.write_text(make_markdown(data),encoding="utf-8")
    print("C3X_PRODUCT_REAL_ENGINE_COMPARISON",data["root_candidates"][0]["facts"]["san"],
          "VS",data["root_candidates"][1]["facts"]["san"],
          "REPORT_SHA",sha(dest),"MARKDOWN_SHA",sha(md),flush=True)


if __name__=="__main__":
    main()
