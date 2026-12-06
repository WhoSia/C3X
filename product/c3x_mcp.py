"""Optional local stdio MCP transport; no HTTP listener or LLM dependency."""
import argparse
from typing import Any
from mcp.server.fastmcp import FastMCP
from c3x_analysis_application import AnalysisApplication, NativeEngineSessions
from c3x_explain_two_moves import evaluation_profile
from c3x_harness import ChessStudyHarness

def build_server(harness: ChessStudyHarness):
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
    def probe_reply(fen: str, candidate: str, reply: str,
                    history: list[str] | None = None, nodes: int = 40000) -> dict[str, Any]:
        """Investigate one specified legal candidate and opponent reply for offline
        study or completed-game review only. One forced-reply search, with a
        root-mover score and replay-grounded evidence. Nodes is 40000 or 120000
        (requested, not a hard limit). This does not rank all other replies.
        Supply standard-start history only when known and matching the FEN.
        """
        return harness.probe_reply(fen, candidate, reply, history, nodes)

    return mcp

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stockfish", required=True)
    p.add_argument("--evaluation-mode", choices=("classical", "nnue"), default="classical")
    p.add_argument("--nnue-file")
    p.add_argument("--maia-checkpoint")
    args = p.parse_args()
    profile = evaluation_profile(args.evaluation_mode, args.nnue_file)
    policy = None
    if args.maia_checkpoint:
        from c3x_assistant_maia import MaiaPolicy
        policy = MaiaPolicy(args.maia_checkpoint)
    app = AnalysisApplication(NativeEngineSessions(args.stockfish, profile),
                              human_policy=policy)
    build_server(ChessStudyHarness(app)).run(transport="stdio")

if __name__ == "__main__":
    main()
