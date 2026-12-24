#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Schema validation + template presence tests (stdlib only)."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import validate_evidence_pack as v  # noqa: E402

SCHEMA = json.loads((ROOT / "templates" / "evidence_pack.schema.json").read_text(encoding="utf-8"))
PILOT = ROOT.parents[2] / "docs" / "research" / "paper_agentic_pilot_20261224" / "evidence_pack.json"


class TestEvidencePackSchema(unittest.TestCase):
    def test_pilot_evidence_pack_valid(self):
        errors = v.validate_file(PILOT)
        self.assertEqual(errors, [], errors)

    def test_schema_is_draft_2020_12(self):
        self.assertEqual(SCHEMA["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertIn("claims", SCHEMA["required"])
        self.assertFalse(SCHEMA["additionalProperties"])

    def test_missing_required_fails(self):
        data = json.loads(PILOT.read_text(encoding="utf-8"))
        del data["claims"]
        errors = v.validate(data, SCHEMA)
        self.assertTrue(any("missing required property 'claims'" in e for e in errors))

    def test_extra_property_fails(self):
        data = json.loads(PILOT.read_text(encoding="utf-8"))
        data["unexpected"] = 1
        errors = v.validate(data, SCHEMA)
        self.assertTrue(any("additional property 'unexpected'" in e for e in errors))

    def test_bad_source_id_pattern_fails(self):
        data = json.loads(PILOT.read_text(encoding="utf-8"))
        data["claims"][0]["source_ids"] = ["X1"]
        errors = v.validate(data, SCHEMA)
        self.assertTrue(any("does not match pattern" in e for e in errors))

    def test_role_writes_no_prose_must_be_true(self):
        data = json.loads(PILOT.read_text(encoding="utf-8"))
        data["constraints"]["role_writes_no_prose"] = False
        errors = v.validate(data, SCHEMA)
        self.assertTrue(any("expected constant True" in e for e in errors))

    def test_status_not_empty(self):
        data = json.loads(PILOT.read_text(encoding="utf-8"))
        data["claims"][0]["status"] = ""
        errors = v.validate(data, SCHEMA)
        self.assertTrue(any("shorter than 1" in e for e in errors))

    def test_cli_ok_and_invalid(self):
        res = subprocess.run([sys.executable, str(ROOT / "tests" / "validate_evidence_pack.py"), str(PILOT)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("OK", res.stdout)


class TestTemplatesPresent(unittest.TestCase):
    REQUIRED = [
        "00_PITCH_CARD_TEMPLATE.md",
        "01_evidence_packager_prompt.md",
        "evidence_pack.schema.json",
        "02_steelman_critic_prompt.md",
        "03_cold_drafter_prompt.md",
        "04_cut_25_pass_prompt.md",
        "05_blind_cold_reader_prompt.md",
        "WORKFLOW_README.md",
        "style_anchor/_README.md",
    ]

    def test_all_templates_exist(self):
        for name in self.REQUIRED:
            path = ROOT / "templates" / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 500, name)

    def test_required_phrases(self):
        t = ROOT / "templates"
        pitch = (t / "00_PITCH_CARD_TEMPLATE.md").read_text(encoding="utf-8")
        for phrase in ("3각도", "전/후", "가장 센 반론", "모범 논문 앵커", "[저자]", "승인"):
            self.assertIn(phrase, pitch)
        pack = (t / "01_evidence_packager_prompt.md").read_text(encoding="utf-8")
        self.assertIn("문장을 쓰지 않는다", pack)
        self.assertIn("JSON", pack)
        steel = (t / "02_steelman_critic_prompt.md").read_text(encoding="utf-8")
        for phrase in ("Steelman-First", "1쪽", "틀렸다", "저자 편"):
            self.assertIn(phrase, steel)
        drafter = (t / "03_cold_drafter_prompt.md").read_text(encoding="utf-8")
        for phrase in ("WRITING 4.0", "800~1,500단어", "1~2문단", "register", "들어오지 않는다"):
            self.assertIn(phrase, drafter)
        cut = (t / "04_cut_25_pass_prompt.md").read_text(encoding="utf-8")
        for phrase in ("25%", "사실 손실 0", "추가 금지"):
            self.assertIn(phrase, cut)
        reader = (t / "05_blind_cold_reader_prompt.md").read_text(encoding="utf-8")
        for phrase in ("초고만", "허풍 채점", "독립 심사가 아니다"):
            self.assertIn(phrase, reader)
        wf = (t / "WORKFLOW_README.md").read_text(encoding="utf-8")
        self.assertIn("mermaid", wf)
        self.assertIn("사용자 1클릭", wf)

    def test_pilot_artifacts_exist(self):
        p = ROOT.parents[2] / "docs" / "research" / "paper_agentic_pilot_20261224"
        for name in ("DIAGNOSIS.md", "00_PITCH_CARD_C3X.md", "evidence_pack.json",
                     "STEELMAN_FIRST_sample.md", "REVERSE_OUTLINE_draft2.md",
                     "slop_report_draft2_living.txt"):
            self.assertTrue((p / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
