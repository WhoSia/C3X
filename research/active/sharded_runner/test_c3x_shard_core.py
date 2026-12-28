"""Offline tests for c3x_shard_core.py: sharding, exclusions, gates, rows, summary.

No engine is started here; engine probes are represented by plain dicts and the
PGN fixtures are generated with python-chess in a temporary folder.
"""
import json
import tempfile
import unittest
from pathlib import Path

import chess
import chess.pgn

import c3x_shard_core as C


def _board_from_moves(moves):
    """Replay a UCI move list from the standard start position."""
    board = chess.Board()
    for uci in moves:
        board.push(chess.Move.from_uci(uci))
    return board


def _set_headers(game, headers):
    """Copy PGN header fields onto a python-chess Game."""
    for key, value in headers.items():
        game.headers[key] = value


def make_pgn_text(games):
    """Build PGN text from [(headers, move_uci_list), ...] using python-chess."""
    blocks = []
    for headers, moves in games:
        game = chess.pgn.Game.from_board(_board_from_moves(moves))
        _set_headers(game, headers)
        blocks.append(str(game).strip() + "\n")
    return "\n".join(blocks)


SHUFFLE = ["g1f3", "g8f6", "f3g1", "f6g8"] * 9  # 36 plies, legal forever


def probe(role="primary", engine_id="SF19", uci_name="Stockfish 19", bench=None, sha="a" * 64, ok=True, can_forbid=True):
    """A probe dict in the shape probe_engine returns."""
    return {"role": role, "engine_id": engine_id, "path": "<USER_HOME>\\engines\\sf.exe", "args": [],
            "exists": ok, "sha256": sha, "bytes": 10, "uci_name": uci_name if ok else "", "uci_author": "x",
            "bench": bench, "probe_ok": ok, "can_forbid": can_forbid, "error": "" if ok else "ENGINE_MISSING"}


class CoreUnitTests(unittest.TestCase):
    def test_mode_aliases(self):
        self.assertEqual(C.normalise_mode("exploratory"), "exploratory_unpatched")
        self.assertEqual(C.normalise_mode("g1_strict"), "g1_strict")
        with self.assertRaises(ValueError):
            C.normalise_mode("nope")

    def test_game_id_is_stable_and_case_insensitive(self):
        moves = ["e2e4", "e7e5"]
        a = C.game_id_for({"White": "Alpha", "Black": "Beta", "Date": "2015.01.01", "Result": "1-0"}, moves)
        b = C.game_id_for({"White": " alpha ", "Black": "BETA", "Date": "2015.01.01", "Result": "1-0"}, moves)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 16)
        c = C.game_id_for({"White": "Alpha", "Black": "Beta", "Date": "2015.01.01", "Result": "1-0"}, ["e2e4"])
        self.assertNotEqual(a, c)

    def test_mask_home_replaces_user_paths(self):
        masked = C.mask_home("C:\\Users\\someone\\Documents\\C3X\\tmp")
        self.assertNotIn("someone", masked)
        self.assertIn("<USER_HOME>", masked)
        self.assertIn("<USER_HOME>", C.mask_home("/home/someone/x"))

    def test_read_pgn_keeps_30_ply_games_and_dedupes_moves(self):
        good = {"Event": "Test Open 2015", "White": "A", "Black": "B", "Date": "2015.05.05", "Result": "1-0"}
        short = dict(good, White="C", Black="D")
        text = make_pgn_text([(good, SHUFFLE), (good, SHUFFLE), (short, SHUFFLE[:20])])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "games.pgn"
            path.write_text(text, encoding="utf-8")
            games, stats = C.read_pgn(path)
        self.assertEqual(len(games), 1)
        self.assertEqual(stats["parsed"], 3)
        self.assertEqual(stats["duplicate_moves"], 1)
        self.assertEqual(stats["skipped"], 1)
        self.assertEqual(games[0]["event"], "Test Open 2015")
        self.assertEqual(len(games[0]["moves"]), 36)

    def test_corus_2004_2010_is_excluded_and_listed_ids_too(self):
        games = [
            {"game_id": "a1", "move_hash": "h1", "event": "Corus Chess 2007", "date": "2007.01.20"},
            {"game_id": "a2", "move_hash": "h2", "event": "Tata Steel 2015", "date": "2015.01.20"},
            {"game_id": "a3", "move_hash": "h3", "event": "Test Open 2015", "date": "2015.05.05"},
        ]
        kept, dropped = C.exclude_games(games, {"game_ids": {"a3"}, "move_hashes": set()})
        self.assertEqual([g["game_id"] for g in kept], ["a2"])
        self.assertEqual({d["reason"] for d in dropped}, {"corus_2004_2010", "exclusion_list"})

    def test_load_exclusions_reads_sets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "excl.json"
            path.write_text(json.dumps({"game_ids": ["x"], "move_hashes": ["y"]}), encoding="utf-8")
            got = C.load_exclusions(path)
        self.assertEqual(got["game_ids"], {"x"})
        self.assertEqual(got["move_hashes"], {"y"})
        self.assertEqual(C.load_exclusions(None), {"game_ids": set(), "move_hashes": set()})

    def _games(self, count):
        return [{"game_id": f"g{i:03d}", "move_hash": f"h{i}", "event": "E", "date": "2015", "moves": ["e2e4"]} for i in range(count)]

    def test_modulo_shards_partition_without_overlap(self):
        games = self._games(23)
        seen = []
        for index in range(4):
            spec = C.RunSpec(mode=C.MODE_EXPLORATORY, pgn=Path("x.pgn"), shard_index=index, shard_count=4)
            picked = C.select_games(games, spec)
            seen += [g["game_id"] for g in picked["games"]]
            self.assertEqual(picked["selection"]["kind"], "modulo")
        self.assertEqual(sorted(seen), sorted(g["game_id"] for g in games))
        self.assertEqual(len(seen), 23)

    def test_block_selection_and_validation(self):
        games = self._games(130)
        spec = C.RunSpec(mode=C.MODE_G1, pgn=Path("x.pgn"), block_start=2, block_end=2)
        picked = C.select_games(games, spec)
        self.assertEqual(len(picked["games"]), 60)
        self.assertEqual({picked["blocks"][g["game_id"]] for g in picked["games"]}, {2})
        self.assertEqual(picked["selection"]["kind"], "blocks")
        bad = C.RunSpec(mode=C.MODE_G1, pgn=Path("x.pgn"), block_start=0, block_end=13)
        with self.assertRaises(ValueError):
            C.select_games(games, bad)
        bad_shard = C.RunSpec(mode=C.MODE_EXPLORATORY, pgn=Path("x.pgn"), shard_index=4, shard_count=4)
        with self.assertRaises(ValueError):
            C.select_games(games, bad_shard)

    def test_g1_gate_requires_both_bench_pins_and_sha_pins(self):
        specs = [C.EngineSpec("sf16", "SF16-patched", "a", [], "b" * 64, 2593605),
                 C.EngineSpec("sf17", "SF17.1-patched", "b", [], "c" * 64, 2030154)]
        good = [probe("sf16", "SF16-patched", "Stockfish 16", 2593605, "b" * 64),
                probe("sf17", "SF17.1-patched", "Stockfish 17.1", 2030154, "c" * 64)]
        self.assertEqual(C.check_gate(C.MODE_G1, good, specs), [])
        bad_bench = [dict(good[0], bench=123), good[1]]
        self.assertTrue(any("BENCH_MISMATCH" in p for p in C.check_gate(C.MODE_G1, bad_bench, specs)))
        bad_sha = [good[0], dict(good[1], sha256="d" * 64)]
        self.assertTrue(any("SHA256_MISMATCH" in p for p in C.check_gate(C.MODE_G1, bad_sha, specs)))
        norequired = [C.EngineSpec("sf16", "SF16-patched", "a", [], "b" * 64, 2593605),
                      C.EngineSpec("sf17", "SF17.1-patched", "b", [], "", 2030154)]
        self.assertTrue(any("SHA256_PIN_REQUIRED" in p for p in C.check_gate(C.MODE_G1, good, norequired)))
        missing_probe = [good[0]]
        self.assertTrue(any("ENGINE_NOT_CONFIGURED" in p for p in C.check_gate(C.MODE_G1, missing_probe, specs)))

    def test_g1_gate_refuses_an_engine_that_cannot_forbid(self):
        # A stock build has the same bench as the patched one: the block is silent when unset.
        specs = [C.EngineSpec("sf16", "SF16", "a", [], "b" * 64, 2593605),
                 C.EngineSpec("sf17", "SF17.1-patched", "b", [], "c" * 64, 2030154)]
        sf17 = probe("sf17", "SF17.1-patched", "Stockfish 17.1", 2030154, "c" * 64)
        for answer in (False, None):
            stock = probe("sf16", "SF16", "Stockfish 16", 2593605, "b" * 64, can_forbid=answer)
            self.assertEqual(C.check_gate(C.MODE_G1, [stock, sf17], specs),
                             ["sf16: CANNOT_FORBID (the move block is not in this binary)"])

    def test_exploratory_gate_refuses_a_g1_patched_engine(self):
        specs = [C.EngineSpec("primary", "X", "a")]
        normal = [probe(bench=9000000)]
        self.assertEqual(C.check_gate(C.MODE_EXPLORATORY, normal, specs), [])
        hacked = [probe(bench=2593605, engine_id="X")]
        self.assertTrue(any("G1_PATCHED_ENGINE_IN_EXPLORATORY" in p for p in C.check_gate(C.MODE_EXPLORATORY, hacked, specs)))
        broken = [probe(ok=False)]
        self.assertTrue(any("ENGINE_PROBE_FAILED" in p for p in C.check_gate(C.MODE_EXPLORATORY, broken, specs)))

    def test_output_stem_names(self):
        e = [C.EngineSpec("primary", "SF-dev-20261226", "a")]
        spec = C.RunSpec(mode=C.MODE_EXPLORATORY, pgn=Path("x.pgn"), shard_index=2, shard_count=4, engines=e)
        self.assertEqual(C.output_stem(spec), "exploratory_unpatched_shard_02_of_04_SF-dev-20261226")
        g1 = C.RunSpec(mode=C.MODE_G1, pgn=Path("x.pgn"), block_start=1, block_end=3)
        self.assertEqual(C.output_stem(g1), "g1_strict_blocks_01-03")

    def test_stamp_row_keeps_modes_apart(self):
        game = {"game_id": "g1", "move_hash": "h", "event": "E", "round": "1", "white": "W", "black": "B",
                "date": "2015.01.01", "result": "1-0", "moves": [SHUFFLE[0]]}
        selection = {"blocks": {"g1": 1}, "selection": {"kind": "modulo", "shard_index": 0, "shard_count": 1,
                                                          "block_start": None, "block_end": None}}
        exp_spec = C.RunSpec(mode=C.MODE_EXPLORATORY, pgn=Path("x.pgn"), max_depth=16, movetime_ms=100,
                             engines=[C.EngineSpec("primary", "SF19", "a")])
        row = C.base_row(game, exp_spec, selection)
        C.stamp_row(row, C.MODE_EXPLORATORY, [probe(engine_id="SF19", bench=111)], exp_spec)
        self.assertEqual(row["mode"], "exploratory_unpatched")
        for key in ("game_id", "event", "ply", "fen", "engine_id", "bench", "depth", "sha256", "mode"):
            self.assertIn(key, row)
        self.assertEqual(row["depth"], 16)
        self.assertEqual(row["engines"]["primary"]["bench"], 111)
        g1_spec = C.RunSpec(mode=C.MODE_G1, pgn=Path("x.pgn"))
        prow = [probe("sf16", "SF16-patched", "Stockfish 16", 2593605, "b" * 64),
                probe("sf17", "SF17.1-patched", "Stockfish 17.1", 2030154, "c" * 64)]
        grow = C.base_row(game, g1_spec, selection)
        C.stamp_row(grow, C.MODE_G1, prow, g1_spec)
        self.assertEqual(grow["mode"], "g1_strict")
        self.assertEqual(grow["depth"], 20)
        self.assertEqual(grow["engines"]["sf17"]["bench"], 2030154)
        self.assertEqual(grow["depths"], [18, 19, 20])

    def test_exploratory_kind_thresholds(self):
        self.assertEqual(C.exploratory_kind({"18": -120, "19": -140, "20": -160}), "MISTAKE")
        self.assertEqual(C.exploratory_kind({"18": -30, "19": -50, "20": -70}), "INACCURACY")
        self.assertEqual(C.exploratory_kind({"18": 10, "19": 0, "20": -20}), "SOUND")
        self.assertEqual(C.exploratory_kind({"18": None, "19": -100, "20": -100}), "HOLD")

    def test_summary_counts_and_missing_cap(self):
        spec = C.RunSpec(mode=C.MODE_EXPLORATORY, pgn=Path("x.pgn"), engines=[C.EngineSpec("primary", "SF19", "a")])
        picked = {"parse_stats": {"parsed": 2}, "excluded": [{"reason": "corus_2004_2010"}]}
        rows = [{"status": "ok"}] * 20 + [{"status": "no_candidate"}] * 3 + [{"status": "engine_error"}]
        probes = [probe(bench=777)]
        summary = C.summarise(spec, picked, probes, rows, {"selected": 24, "new_rows": 24}, "2026-12-27T00:00:00Z")
        self.assertEqual(summary["counts"], {"ok": 20, "no_candidate": 3, "engine_error": 1})
        self.assertEqual(summary["missing"], 1)
        self.assertTrue(summary["missing_cap_ok"])
        self.assertEqual(summary["excluded"]["by_reason"], {"corus_2004_2010": 1})
        heavy = [{"status": "engine_error"}] * 6 + [{"status": "ok"}] * 94
        summary2 = C.summarise(spec, picked, probes, heavy, {"selected": 100}, "t")
        self.assertFalse(summary2["missing_cap_ok"])
        self.assertAlmostEqual(summary2["missing_share"], 0.06)

    def test_resume_keys_and_rows_file(self):
        g1 = {"game_id": "g1", "mode": "g1_strict"}
        exp = {"game_id": "g1", "mode": "exploratory_unpatched", "engine_id": "SF19"}
        self.assertEqual(C.resume_key(g1, C.MODE_G1), ("g1",))
        self.assertEqual(C.resume_key(exp, C.MODE_EXPLORATORY), ("g1", "SF19"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.jsonl"
            path.write_text(json.dumps(g1) + "\n" + json.dumps({"game_id": "g2", "mode": "g1_strict"}) + "\n", encoding="utf-8")
            rows = C.load_rows(path)
        self.assertEqual([r["game_id"] for r in rows], ["g1", "g2"])
        self.assertEqual(C.load_rows(Path(tmp) / "missing.jsonl"), [])


if __name__ == "__main__":
    unittest.main()
