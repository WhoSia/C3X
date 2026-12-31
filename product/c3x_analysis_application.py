"""C3X application use cases and engine resource boundary.

Transport-independent orchestration; domain calculations remain in their
existing modules. Dependencies are injected by composition, not inheritance.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Callable, ContextManager, Protocol
import chess
import chess.engine
from c3x_engine_lines import LastLineBounds
from c3x_explain_two_moves import (board_from_history, generate, make_markdown,
    verify_board_and_pair, configure_engine)
from c3x_depth_stability import depth_profile
from c3x_concept_contrast import contrast, markdown_append
from c3x_dynamics_report import from_board as concept_dynamics, markdown as dynamics_markdown
from c3x_recursive_strategy import produce as produce_two_layer_strategy
from c3x_metamorphic_gap_audit import case_analysis as analyze_mirror_gap
from c3x_evidence_strategy_commentary import annotate as source_plan_commentary, markdown as strategy_markdown
from c3x_rival_scout import select_distinct_rival
from c3x_game_review import review_game, build_card
from c3x_game_study import study_request,study_game
from c3x_study_plan import plan_request,study_plan
from c3x_plan_coach import produce as produce_plan_coach
from c3x_assistant import analyze as assistant_analyze, summarize as assistant_summary, prompt as assistant_prompt
from c3x_claim_guard import guard_explanation
from c3x_polywdl_bridge import SCHEMA as POLYWDL_SCHEMA, polyglot_key
from c3x_assistant_questions import answer_question
from c3x_focused_probe import probe_request, execute_probe
from c3x_focused_comparison import comparison_request,compare_moves
from c3x_research_application import contrast_request, adaptive_probe, policy_contrast
from c3x_request_contracts import assistant_request
from c3x_request_contracts import (SCHEMA, MAX_POST_BYTES, MAX_PGN_REQUEST_BYTES,
    request_payload, rival_request_payload, pgn_import_payload, legal_request, review_request)

def analyze_payload(payload, engine, provenance=None, analysis_profile="quick"):
    selected_profile = payload.get("analysis_profile", analysis_profile)
    depth_profile(selected_profile)
    original, a, b = verify_board_and_pair(board_from_history(payload["fen"],payload.get("history")),
                                            payload["move_a"], payload["move_b"])
    original_report = generate(original, a.uci(), b.uci(), engine, analysis_profile=selected_profile)
    if provenance is not None:
        original_report["engine_provenance"] = provenance
    concept_report = contrast(original, a.uci(), b.uci())
    if (original_report["input_fen"] != concept_report["source_original_fen"]
        or [r["move_uci"] for r in original_report["root_candidates"]]
           != concept_report["root_moves_uci"]):
        raise RuntimeError("P3_HOLD_P1_P2_RESULT_IDENTITY_MISMATCH")
    dynamics = concept_dynamics(original, original_report)
    return {
        "schema": SCHEMA,
        "fen": original_report["input_fen"],
        "analysis_profile": selected_profile,
        "engine_report": original_report,
        "concept_report": concept_report,
        "concept_dynamics": dynamics,
        "learner_markdown": make_markdown(original_report) +
                            "\n\n" + markdown_append(concept_report) +
                            "\n\n" + dynamics_markdown(dynamics),
        "evidence": {
            "native_stockfish": True,
            "rule_exact_chess_features": True,
            "independent_referee": False,
            "all_opponent_replies_judged": False,
            "source_engine_internal_causality_proven": False,
            "chesscom_user_benchmark_performed": False,
        },
    }



class EngineSessions(Protocol):
    def session(self) -> ContextManager[tuple[chess.engine.SimpleEngine, dict]]: ...


class NativeEngineSessions:
    """Serialize native engine work and close every process, including failure."""
    def __init__(self, engine_path, profile, *, opener=None, configure=None):
        self._path=str(Path(engine_path).expanduser().resolve())
        if not Path(self._path).is_file():
            raise ValueError("P3_STOCKFISH_BINARY_MISSING")
        self._profile=dict(profile)
        self._mutex=Lock()
        self._opener=opener or chess.engine.SimpleEngine.popen_uci
        self._configure=configure or configure_engine

    @contextmanager
    def session(self):
        with self._mutex:
            with self._opener(self._path,timeout=120) as engine:
                try:
                    provenance=self._configure(engine,self._path,self._profile)
                except ValueError as exc:
                    raise RuntimeError("P3_HOLD_WRONG_ENGINE_OR_PROFILE") from exc
                yield LastLineBounds(engine),provenance


@dataclass(frozen=True)
class Route:
    handler: Callable[[bytes],dict]
    max_bytes: int=MAX_POST_BYTES


class AnalysisApplication:
    """Use cases receive validated inputs and depend only on the session port."""
    def __init__(self, sessions: EngineSessions, analysis_profile="quick", *, human_policy=None, language_model=None, reason_engine=None, claim_guard_log=None, polywdl_context=None):
        depth_profile(analysis_profile)
        if polywdl_context is not None and (not isinstance(polywdl_context,dict)
                or polywdl_context.get("schema")!=POLYWDL_SCHEMA):
            raise ValueError("POLYWDL_CONTEXT_SCHEMA")
        self._polywdl_context=polywdl_context
        self._sessions=sessions
        self._analysis_profile=analysis_profile
        self._human_policy=human_policy
        self._language_model=language_model
        self._claim_guard_log=claim_guard_log
        # Stockfish 16 that can forbid moves (build_castling_engine.py).
        self._reason_engine=reason_engine

    def routes(self):
        return {
            "/api/legal":Route(legal_request),
            "/api/assistant":Route(self.assistant),
            "/api/compare-moves":Route(self.compare_moves),
            "/api/pgn":Route(pgn_import_payload,MAX_PGN_REQUEST_BYTES),
            "/api/rival":Route(self.rival),
            "/api/analyze":Route(self.analyze),
            "/api/strategy":Route(self.strategy),
            "/api/mirror":Route(self.mirror),
            "/api/review":Route(self.review,MAX_PGN_REQUEST_BYTES),
            "/api/study-game":Route(self.study_game,MAX_PGN_REQUEST_BYTES),
            "/api/story":Route(self.story,MAX_PGN_REQUEST_BYTES),
            "/api/why":Route(self.why),
            "/api/study-plan":Route(self.study_plan),
            "/api/review/card":Route(self.card),
            "/api/review/plan":Route(self.plan),
        }

    @staticmethod
    def _pair(raw, *, history=False, profile=False, required_history=None):
        req=request_payload(raw,allow_history=history,allow_analysis_profile=profile)
        if required_history and "history" not in req:
            raise ValueError(required_history)
        board,a,b=verify_board_and_pair(board_from_history(req["fen"],req.get("history")),req["move_a"],req["move_b"])
        return req,board,a,b

    def analyze(self,raw):
        req,_,_,_=self._pair(raw,history=True,profile=True)
        with self._sessions.session() as (engine,provenance):
            report=analyze_payload(req,engine,provenance,self._analysis_profile)
            report["engine_provenance"]=provenance
            return report

    def _reason(self):
        if not self._reason_engine:
            raise ValueError("REASON_ENGINE_REQUIRED")
        return self._reason_engine

    def story(self,raw):
        """Scenes that decided a completed game; about a second or two per move."""
        from c3x_game_story import request, tell_game
        req=request(raw)
        report=tell_game(self._reason(),req["pgn"],req["scenes"])
        # The move-by-move evidence stays available through the CLI.
        return {k:v for k,v in report.items() if k!="moves"}

    def why(self,raw):
        """Which concrete move explains why one candidate is better."""
        from c3x_reason_check import run
        req,_,pair=comparison_request(raw)
        return run(self._reason(),req["fen"],pair)

    def strategy(self,raw):
        req,board,a,b=self._pair(raw,history=True)
        with self._sessions.session() as (engine,provenance):
            report=produce_two_layer_strategy(board,a.uci(),b.uci(),engine,k=2,depth=8)
            annotation=source_plan_commentary(report)
            report["evidence_verified_strategy_explanation"]=annotation
            report["evidence_verified_strategy_markdown"]=strategy_markdown(annotation)
            report["engine_provenance"]=provenance
            return report

    def mirror(self,raw):
        req,_,a,b=self._pair(raw)
        with self._sessions.session() as (engine,provenance):
            report=analyze_mirror_gap(req["fen"],a.uci(),b.uci(),engine,case_id="user_selected_fen_local_not_frozen")
            report["engine_provenance"]=provenance
            return report

    def rival(self,raw):
        req=rival_request_payload(raw)
        board=board_from_history(req["fen"],req.get("history"))
        try:
            played=chess.Move.from_uci(req["played_uci"])
        except ValueError as exc:
            raise ValueError("P3_RIVAL_BAD_PLAYED_MOVE") from exc
        if not board.is_valid() or board.is_game_over(claim_draw=False) or played not in board.legal_moves:
            raise ValueError("P3_RIVAL_PLAYED_MOVE_NOT_LEGAL")
        with self._sessions.session() as (engine,provenance):
            report=select_distinct_rival(board,played.uci(),engine,depth=req.get("scout_depth",9))
            report["fen"]=board.fen(en_passant="fen")
            report["engine_provenance"]=provenance
            return report

    def study_plan(self,raw):
        req,board,move=plan_request(raw)
        with self._sessions.session() as (engine,provenance):
            report=study_plan(board,move,engine)
        report["engine_provenance"]=provenance
        report["history"]=req.get("history")
        return report

    def study_game(self,raw):
        game,side,limit=study_request(raw)
        with self._sessions.session() as (engine,provenance):
            report=study_game(game,side,limit,engine)
        report["engine_provenance"]=provenance
        return report

    def review(self,raw):
        req=review_request(raw)
        with self._sessions.session() as (engine,provenance):
            return review_game(req["pgn"],engine,provenance,max_cards=req["max_cards"])

    def card(self,raw):
        req,board,a,b=self._pair(raw,history=True,profile=True,required_history="P8_HISTORY_REQUIRED")
        row={"ply":len(board.move_stack)+1,
             "display_label":f"{board.fullmove_number}{'.' if board.turn else '...'} {board.san(a)}",
             "fen_before":board.fen(en_passant="fen"),"played_uci":a.uci(),"rival_uci":b.uci(),
             "played_san":board.san(a),"rival_san":board.san(b)}
        with self._sessions.session() as (engine,provenance):
            return build_card(board,row,"USER_SELECTED",engine,provenance,profile=req.get("analysis_profile","quick"))

    def plan(self,raw):
        _,board,a,b=self._pair(raw,history=True,required_history="P10_HISTORY_REQUIRED")
        with self._sessions.session() as (engine,provenance):
            report=produce_plan_coach(board,a.uci(),b.uci(),engine)
            report["engine_provenance"]=provenance
            return report

    def compare_moves(self,raw):
        req,board,pair=comparison_request(raw)
        with self._sessions.session() as (engine,provenance):
            report=compare_moves(board,pair,engine,req["nodes"])
        report["engine_provenance"]=provenance
        report["history"]=req.get("history")
        return report

    def probe_reply(self, raw):
        req, board, child, candidate, reply = probe_request(raw)
        with self._sessions.session() as (engine, provenance):
            report = execute_probe(board, child, candidate, reply, req["nodes"], engine)
            report["engine_provenance"] = provenance
        report["history"] = req.get("history")
        return report

    def adaptive_reply(self,raw):
        req,board,child,candidate,reply=probe_request(raw)
        if req["nodes"]!=40000:
            raise ValueError("ADAPTIVE_FIXED_BUDGET")
        with self._sessions.session() as (engine,provenance):
            report=adaptive_probe(board,child,candidate,reply,engine)
        return {"schema":"c3x-adaptive-reply-v1","fen":board.fen(en_passant="fen"),
                "history":req.get("history"),"candidate":candidate.uci(),"reply":reply.uci(),
                "engine_provenance":provenance,**report}

    def compare_policies(self,raw):
        req,board,a,b=contrast_request(raw)
        policies=None
        if self._human_policy is not None:
            policies=[]
            for m in (a,b):
                child=board.copy(stack=True);child.push(m)
                policies.append(self._human_policy(child,req["elo"]))
        with self._sessions.session() as (engine,provenance):
            report=policy_contrast(board,a,b,engine,policies,req["elo"])
        report["engine_provenance"]=provenance
        report["history"]=req.get("history")
        report["elo"]=req["elo"] if policies is not None else None
        return report

    def assistant_evidence(self,raw):
        req,b=assistant_request(raw)
        policy=self._human_policy(b,req["elo"]) if self._human_policy is not None else None
        with self._sessions.session() as (engine,provenance):
            report=assistant_analyze(b,engine,policy=policy,manual=req.get("manual"),nodes=req["nodes"])
            report["engine_provenance"]=provenance
        report["elo"]=req["elo"] if policy is not None else None
        report["history_supplied"]="history" in req
        report["question"]=req["question"]
        report["question_answer"]=answer_question(report,req["question"])
        return report

    def assistant(self,raw):
        report=self.assistant_evidence(raw)
        report["explanation"]=assistant_summary(report)
        report["language_status"]="DETERMINISTIC"
        report["language_prompt"]=assistant_prompt(report,report["question"])
        if self._language_model is not None:
            try:
                answer=self._language_model(report["language_prompt"])
                if not isinstance(answer,str) or not answer.strip():raise ValueError("ASSISTANT_LLM_EMPTY")
                report["model_explanation"]=answer
                report["language_status"]="MODEL_DRAFT_UNVERIFIED"
                bridge,status={},None
                if self._polywdl_context is not None:
                    # The guard does not compare positions, so this caller must.
                    same=self._polywdl_context.get("polyglot_key")==polyglot_key(report["fen"])
                    status="APPLIED" if same else "IGNORED_POSITION_MISMATCH"
                    if same:bridge["polywdl"]=self._polywdl_context
                guard=guard_explanation(report,answer,source="model_draft",**bridge,
                                        log_path=self._claim_guard_log,
                                        context={"model":str((report.get("engine_provenance") or {}).get("engine_name"))})
                if status:report["polywdl_context_status"]=status
                report["claim_guard"]=guard
                report["guarded_explanation"]=guard["guarded_text"]
            except (OSError,RuntimeError,ValueError,TimeoutError):
                report["language_status"]="MODEL_UNAVAILABLE_DETERMINISTIC_RETAINED"
        return report
