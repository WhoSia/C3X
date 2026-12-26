"""Static checks for C3X_SHARD_RUNNER.ps1 (PowerShell 5.1) and the manifest template.

No PowerShell runtime is needed: the checks are a static lint (ASCII only, no
PS7-only operators, balanced delimiters, no user name) plus required-parameter
and feature literals, and a JSON contract check of C3X_SHARD_MANIFEST_TEMPLATE.json.
"""
import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PS1 = HERE / "C3X_SHARD_RUNNER.ps1"
MANIFEST = HERE / "C3X_SHARD_MANIFEST_TEMPLATE.json"

OPENERS = {"(": "(", "{": "{", "[": "["}
CLOSERS = {")": "(", "}": "{", "]": "["}
FORBIDDEN = (
    (r"\?\?", "null-coalescing ??"),
    (r"\?\.", "null-conditional ?."),
    (r"&&", "pipeline chain &&"),
    (r"\|\|", "pipeline chain ||"),
    (r"-AsHashtable", "-AsHashtable (PS6+)"),
    (r"\$PSStyle", "$PSStyle (PS7+)"),
    (r"ForEach-Object\s+-Parallel", "ForEach-Object -Parallel (PS7+)"),
    (r"Join-String", "Join-String (PS7+)"),
    (r"utf8NoBOM", "utf8NoBOM name (PS6+)"),
    (r"::new\(", "::new()"),
    (r"ConvertFrom-Json\s+[^\r\n]*-Depth", "ConvertFrom-Json -Depth (PS7+)"),
)


def strip_ps_literals(text):
    """Remove PowerShell comments and quoted strings so delimiter lint sees code only."""
    text = re.sub(r"(?s)<#.*?#>", " ", text)
    text = re.sub(r"(?m)#.*$", " ", text)
    text = re.sub(r"'[^']*'", "''", text)
    return re.sub(r'"[^"]*"', '""', text)


def delimiters_balanced(text):
    """Check (), [] and {} balance in the stripped PowerShell source."""
    openers = dict(OPENERS)
    closers = dict(CLOSERS)
    stack = []
    for pos, ch in enumerate(strip_ps_literals(text)):
        if ch in openers:
            stack.append(ch)
        elif ch in closers:
            if not stack or stack[-1] != closers[ch]:
                return False, f"unmatched {ch} at {pos}"
            stack.pop()
    if stack:
        return False, f"unclosed {stack[-1]}"
    return True, "balanced"


class PowerShellStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = PS1.read_text(encoding="utf-8")

    def test_ps1_is_ascii_and_has_no_user_name_or_hardcoded_user_path(self):
        non_ascii = [c for c in self.src if ord(c) >= 128]
        self.assertEqual(non_ascii, [])
        self.assertNotIn("kimwo", self.src.lower())
        self.assertIsNone(re.search(r"[A-Za-z]:\\Users\\", self.src))
        self.assertIn("$env:USERPROFILE", self.src)
        self.assertIn("$env:LOCALAPPDATA", self.src)

    def test_ps1_has_no_ps7_only_syntax(self):
        hits = [label for pattern, label in FORBIDDEN if re.search(pattern, self.src)]
        self.assertEqual(hits, [])

    def test_ps1_delimiters_are_balanced(self):
        ok, detail = delimiters_balanced(self.src)
        self.assertTrue(ok, detail)

    def test_ps1_declares_every_contracted_parameter(self):
        required = [
            "[ValidateSet('exploratory', 'g1_strict')]", "[string]$Mode", "[string]$PgnPath",
            "[int]$ShardIndex", "[int]$ShardCount", "[int]$BlockStart", "[int]$BlockEnd",
            "[switch]$Resume", "[switch]$DryRun", "[switch]$Cleanup", "[switch]$PublishResults",
            "[int]$Threads", "[int]$MovetimeMs", "[int]$MaxDepth", "[string]$EngineId",
            "[string]$EnginePath", "[string]$Sf16Path", "[string]$Sf17Path", "[string]$Sf17Sha256",
            "[string]$ExcludeFile", "[string]$PythonPath",
        ]
        missing = [item for item in required if item not in self.src]
        self.assertEqual(missing, [])

    def test_ps1_wires_core_aggregate_git_publish_and_cleanup(self):
        required = [
            "c3x_shard_core.py", "c3x_shard_aggregate.py", "'plan'", "'run'", "'--resume'", "'--mode'",
            "git -C $RepoRoot add", "user.name=WhoSia", "user.email=71053804+WhoSia@users.noreply.github.com",
            "push origin HEAD:main", "check_commit_identity.py", "Remove-Item -LiteralPath",
            "tmp\\shard_runner", "__pycache__", "LucasChessR", "stockfish dev-20261226-2ff5946d",
            "lc0 v0.33.0-rc0-dnnl", "dragon-64bit-avx2.exe", "Mask-Home", "<USER_HOME>",
            "results", "FAIL_CLOSED", "Publish-Results", "Remove-TempFolders",
        ]
        missing = [item for item in required if item not in self.src]
        self.assertEqual(missing, [])

    def test_ps1_g1_strict_refuses_missing_pins_before_running(self):
        g1_block = self.src[self.src.index("if ($Mode -eq 'g1_strict')"):self.src.index("if ($DryRun)")]
        self.assertIn("-not $Sf16Path -or -not $Sf17Path", g1_block)
        self.assertIn("-not $Sf17Sha256", g1_block)
        self.assertIn("exit 2", g1_block)


class ManifestTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_contract_numbers_match_the_sealed_preregistration(self):
        c = self.doc["g1_contract"]
        self.assertEqual((c["blocks"], c["block_size_games"], c["total_games"]), (12, 60, 720))
        self.assertEqual((c["interim_integrity_games"], c["silent_stop_rows"]), (360, 84))
        self.assertEqual((c["expected_refutations"], c["expected_silent_rows"]), (226, 84))
        self.assertAlmostEqual(c["power_at_diagnostic_rate"], 0.8061)
        self.assertEqual(sorted(c["falsification"]), ["F1", "F2", "F3", "F4", "F5"])

    def test_every_candidate_event_is_marked_unverified_with_null_counts(self):
        events = self.doc["candidate_events"]
        self.assertGreaterEqual(len(events), 4)
        for event in events:
            self.assertIs(event["verified"], False)
            self.assertIsNone(event["games"])
            self.assertIsNone(event["sha256"])
            self.assertIsNone(event["files"])
            self.assertIn("201", event["years"])

    def test_exclusion_section_states_the_unbuilt_hash_list_honestly(self):
        ex = self.doc["exclusion"]["corus_2004_2010"]
        self.assertIn("header_rule", ex)
        self.assertIn("UNVERIFIED", ex["full_hash_list"])
        self.assertIn("game_ids", ex["exclusion_file_schema"])
        self.assertIn("move_hashes", ex["exclusion_file_schema"])
        self.assertIn("UNVERIFIED", self.doc["exclusion"]["earlier_c3x_loops"]["status"])

    def test_engine_pins_are_recorded_with_the_17_unconfirmed_gap(self):
        pins = self.doc["pins"]
        self.assertEqual(pins["sf16"]["bench"], 2593605)
        self.assertEqual(pins["sf17"]["bench"], 2015154)
        self.assertEqual(len(pins["sf16"]["patched_binary_sha256_recorded"].split()[0]), 64)
        self.assertIsNone(pins["sf17"]["patched_binary_sha256_recorded"])
        self.assertIn("build_castling_engine.py", pins["sf16"]["builder"])
        self.assertIn("build_reason_engine_171.py", pins["sf17"]["builder"])
        self.assertTrue(self.doc["unconfirmed"])


if __name__ == "__main__":
    unittest.main()
