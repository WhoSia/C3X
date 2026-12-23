"""Optional local stdio MCP transport; no HTTP listener or LLM dependency."""
import argparse
from typing import Any
from mcp.server.fastmcp import FastMCP
from c3x_analysis_application import AnalysisApplication, NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_harness import ChessStudyHarness

# The published tool names; acceptance scripts read them here instead of copying.
DEFAULT_TOOLS = frozenset({"legal_moves", "analyze_position", "study_plan", "study_game", "tell_game", "why_better", "compare_moves", "probe_reply"})
RESEARCH_TOOLS = DEFAULT_TOOLS | {"adaptive_reply", "compare_policies"}


def build_server(harness: ChessStudyHarness, *, research=False):
    mcp = FastMCP("C3X chess study")

    @mcp.tool()
    def legal_moves(fen: str, history: list[str] | None = None) -> dict[str, Any]:
        """List legal moves (UCI and SAN) for an offline study position.
        Standard-start history, if given, must exactly reproduce the FEN.
        Does not start Stockfish."""
        return harness.legal_moves(fen, history)

    @mcp.tool()
    def analyze_position(fen: str, history: list[str] | None = None,
                         manual: str | None = None, elo: int = 1800,
                         nodes: int = 40000, question: str = "") -> dict[str, Any]:
        """Analyze an offline study or completed-game position, never an active
        competitive game. Optional manual is a legal UCI alternative. Nodes
        must be 40000 or 120000 per root search; total search work is reported.
        Scores are from root mover's perspective. Explain only the observed
        lines, not forced outcomes across unsearched replies or engine causality.
        Maia, when configured, estimates human choice, not best play."""
        return harness.analyze_position(fen, history, manual, elo, nodes, question)

    @mcp.tool()
    def study_plan(fen: str,candidate: str,history: list[str] | None=None) -> dict[str,Any]:
        """Explore a specified legal candidate in a completed-game or offline
        study position, with two opponent layers and one engine response per
        sampled opponent move. At most four paths, nine depth-8 searches,
        no hard node cap. Reports actual legal coverage and observed effects."""
        return harness.study_plan(fen,candidate,history)

    @mcp.tool()
    def study_game(pgn: str,side: str="both",max_lessons: int=3) -> dict[str,Any]:
        """Review one declared completed standard-start PGN, at most 200 plies.
        Choose white, black or both and 1–6 lessons. Scout selected plies,
        then compare the actual move with an observed alternative. A scout
        disagreement is not proof of a mistake. Full history is retained."""
        return harness.study_game(pgn,side,max_lessons)

    @mcp.tool()
    def tell_game(pgn: str,scenes: int=7) -> dict[str,Any]:
        """Tell a completed standard-start game as its decisive scenes: how the
        position stood, why a move was natural, what refutes it, what is lost,
        what the better move does, and whether the opponent found it. Needs the
        engine from build_castling_engine.py; one to three minutes per game.
        Retell only what the evidence contains. Motives are possibilities: keep
        "may have". Name moves, tactics and material only as given."""
        return harness.tell_game(pgn,scenes)

    @mcp.tool()
    def why_better(fen: str,candidate_a: str,candidate_b: str) -> dict[str,Any]:
        """Explain why one legal UCI move is better than another in an offline
        study position by forbidding single moves and searching again. A move is
        a reason only when status is EXPLAINS. NOT_SEPARATED means the
        difference is within search noise: then give no reason. Under strength,
        WINS compares the material of two lines; THREATENS is an example of what
        follows the move, not the only reason. Same engine."""
        return harness.why_better(fen,candidate_a,candidate_b)

    @mcp.tool()
    def compare_moves(fen: str,candidate_a: str,candidate_b: str,
                      history: list[str] | None=None,nodes: int=40000) -> dict[str,Any]:
        """Compare two explicit legal UCI moves for offline study/completed games.
        Search only those candidates and up to three sampled replies each.
        Equal requested nodes, not equal search depth or a hard node limit.
        Provides immediate facts, conditional plans and equal-horizon differences.
        Does not certify preference over untested candidates or causal reasons."""
        return harness.compare_moves(fen,candidate_a,candidate_b,history,nodes)

    @mcp.tool()
    def probe_reply(fen: str, candidate: str, reply: str,
                    history: list[str] | None = None, nodes: int = 40000) -> dict[str, Any]:
        """Investigate one specified legal candidate and opponent reply for offline
        study or completed-game review only. One forced-reply search, with a
        root-mover score and replay-grounded evidence. Nodes is 40000 or 120000
        (requested, not a hard limit). This does not rank all other replies.
        Supply standard-start history only when known and matching the FEN.
        """
        return harness.probe_reply(fen, candidate, reply, history, nodes)

    if research:
        @mcp.tool()
        def adaptive_reply(fen: str, candidate: str, reply: str,
                           history: list[str] | None = None) -> dict[str, Any]:
            """Experimental offline-study probe: 40k requested nodes, with one
            40k suffix search if the first PV is short. Preserve both receipts
            and their distinct score origins. Maximum requested 80k, not a
            hard node cap. No live-game assistance or causal guarantee."""
            return harness.adaptive_reply(fen,candidate,reply,history)

        @mcp.tool()
        def compare_policies(fen: str, candidate_a: str, candidate_b: str,
                             history: list[str] | None = None, elo: int = 1800) -> dict[str, Any]:
            """Experimental offline-study comparison of two explicitly chosen
            legal candidates. Candidate-specific engine top two and optional
            human-policy top two, adaptive probes, eight-ply directional
            effects, and missing-mass intervals. Maximum 720k requested
            nodes per call, not a hard node cap. Engine ranks are synthetic
            conditional weights; human policy is a model estimate. One PV
            per reply; no causal, universal strategic or learner claim."""
            return harness.compare_policies(fen,candidate_a,candidate_b,history,elo)
    return mcp

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stockfish", required=True)
    p.add_argument("--evaluation-mode", choices=("classical", "nnue"), default="classical")
    p.add_argument("--nnue-file")
    p.add_argument("--maia-checkpoint")
    p.add_argument("--reason-engine", help="Stockfish 16 from build_castling_engine.py for tell_game and why_better; default: --stockfish")
    p.add_argument("--research", action="store_true", help="Enable experimental bounded study tools")
    args = p.parse_args()
    from c3x_runtime import build_application
    app, _ = build_application(args.stockfish, args.evaluation_mode, args.nnue_file,
                               maia_checkpoint=args.maia_checkpoint, reason_engine=args.reason_engine)
    build_server(ChessStudyHarness(app), research=args.research).run(transport="stdio")

if __name__ == "__main__":
    main()
