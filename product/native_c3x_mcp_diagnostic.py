"""Native MCP acceptance and exposed-cohort diagnostic, not a learner benchmark."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import chess
import chess.engine
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

B5 = "r1bqr1k1/pp1n1pbp/2p2np1/3p4/3Pp3/1PN1P1P1/PBPNQPBP/2KR3R b - - 1 11"
QC3 = "8/3r1p2/2R1pkp1/8/3r1P2/Q6P/5P2/6K1 w - - 3 51"

def replay(fen, line):
    b = chess.Board(fen)
    for u, san in zip(line["uci"], line["san"], strict=True):
        m = chess.Move.from_uci(u)
        assert m in b.legal_moves and b.san(m) == san
        b.push(m)

def b4_witness(probe):
    return any(step["uci"] == "b5b4" and step["actor"] == "own" and
               any(t["square"] == "c3" for t in step["targets"])
               for step in probe["line"]["targets"])

async def run(args):
    script = Path(__file__).with_name("c3x_mcp.py")
    server = StdioServerParameters(command=sys.executable, args=[
        str(script), "--stockfish", args.stockfish, "--evaluation-mode", "nnue",
        "--nnue-file", args.nnue])
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert {t.name for t in tools.tools} == {"legal_moves", "analyze_position", "probe_reply", "compare_moves", "study_game", "study_plan"}
            async def call(name, data):
                result = await session.call_tool(name, data)
                assert not result.isError, result
                return result.structuredContent
            reports = []
            for fen, candidate in [(B5, "b7b5"), (QC3, "a3c3")]:
                board = chess.Board(fen)
                legal = await call("legal_moves", {"fen": fen})
                assert {m["uci"] for m in legal["legal_moves"]} == {m.uci() for m in board.legal_moves}
                r = await call("analyze_position", {"fen": fen, "manual": candidate})
                assert r["engine_provenance"]["engine_name"].startswith("Stockfish 16")
                assert r["engine_provenance"]["evaluation_mode"] == "nnue"
                assert r["best"] == r["candidates"][0]["uci"]
                for c in r["candidates"]:
                    replay(fen, c["main"])
                    assert c["evidence_id"].startswith("sha256:")
                    for reply in c["replies"]:
                        replay(fen, reply["line"])
                reports.append(r)
            invalid = await session.call_tool("probe_reply", {"fen": B5, "candidate": "b7b5", "reply": "0000"})
            assert invalid.isError
            # Frozen diagnostic: every legal immediate response to the exposed b5
            # recommendation, at one fixed requested budget and finite PV horizon.
            # This enumerates first replies, not all downstream continuations.
            board = chess.Board(B5)
            board.push_uci("b7b5")
            replies = sorted(m.uci() for m in board.legal_moves)
            probes = []
            for reply in replies:
                p = await call("probe_reply", {"fen": B5, "candidate": "b7b5", "reply": reply, "nodes": 40000})
                assert p["engine_calls"] == 1 and p["line"]["uci"][:2] == ["b7b5", reply]
                assert p["scope"]["score_pov"] == "root_side_to_move"
                assert p["legal_replies"] == len(replies) and p["sampled_replies"] == 1
                replay(B5, p["line"])
                probes.append(p)
            sampled = next(c for c in reports[0]["candidates"] if c["uci"] == "b7b5")
            sampled_replies = {r["reply_uci"] for r in sampled["replies"]}
            receipt = {"schema": "c3x-native-mcp-diagnostic-v1",
                "integration_positions": len(reports), "tool_count": len(tools.tools),
                "invalid_probe_rejected": True, "first_reply_count": len(replies),
                "first_replies_with_b4_c3_witness": sum(b4_witness(p) for p in probes),
                "sampled_replies": sorted(sampled_replies),
                "sampled_reprobes_with_witness": sum(b4_witness(p) for p in probes if p["reply"] in sampled_replies),
                "non_sampled_replies_with_witness": sum(b4_witness(p) for p in probes if p["reply"] not in sampled_replies),
                "engine_calls": sum(r["engine_calls"] for r in reports) + sum(p["engine_calls"] for p in probes),
                "reported_nodes": sum(r["reported_nodes"] for r in reports) + sum(p["reported_nodes"] for p in probes),
                "scope": "exposed b5 position; one PV per legal first reply; no downstream exhaustiveness or causal proof",
                "analysis": reports, "probes": probes}
            Path(args.output).write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            print("NATIVE_MCP_RECEIPT", json.dumps({k:v for k,v in receipt.items() if k not in ("analysis","probes")}))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--stockfish", required=True)
    p.add_argument("--nnue", required=True)
    p.add_argument("--output", default="native-mcp-receipt.json")
    asyncio.run(asyncio.wait_for(run(p.parse_args()), timeout=900))
