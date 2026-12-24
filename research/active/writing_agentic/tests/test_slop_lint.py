#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for slop_lint.py (standard library unittest only).

Run:  python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import slop_lint as sl  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


def lint_file(name: str, allow_terms=None):
    path = FIX / name
    text = path.read_text(encoding="utf-8")
    return sl.lint_text(text, suffix=path.suffix, allow_terms=allow_terms, source_name=str(path))


def categories(rep, severity=None):
    out = set()
    for f in rep["findings"]:
        if severity is None or f["severity"] == severity:
            out.add(f["category"])
    return out


class TestGoodSamplesPass(unittest.TestCase):
    def test_good_en_pass_zero_errors(self):
        rep = lint_file("good_sample_en.md")
        self.assertEqual(rep["status"], "PASS", [f["message"] for f in rep["findings"] if f["severity"] == "error"])
        self.assertEqual(rep["error_count"], 0)
        self.assertEqual(rep["language"], "en")
        self.assertEqual(rep["metrics"]["workspace_terms"]["count"], 0)

    def test_good_ko_pass_zero_errors(self):
        rep = lint_file("good_sample_ko.md")
        self.assertEqual(rep["status"], "PASS", [f["message"] for f in rep["findings"] if f["severity"] == "error"])
        self.assertEqual(rep["error_count"], 0)
        self.assertEqual(rep["language"], "ko")

    def test_good_txt_pass(self):
        rep = lint_file("good_sample.txt")
        self.assertEqual(rep["status"], "PASS")
        self.assertEqual(rep["error_count"], 0)

    def test_good_samples_have_no_workspace_leak(self):
        for name in ("good_sample_en.md", "good_sample_ko.md", "good_sample.txt"):
            rep = lint_file(name)
            self.assertEqual(rep["metrics"]["workspace_terms"]["count"], 0, name)


class TestSlopSamplesFail(unittest.TestCase):
    def test_slop_en_fail_with_all_categories(self):
        rep = lint_file("slop_sample_en.md")
        self.assertEqual(rep["status"], "FAIL")
        self.assertGreater(rep["error_count"], 10)
        cats = categories(rep, "error")
        for expected in ("banned_terms", "contrastive", "hedge", "burstiness",
                         "cut_last_sentence", "workspace_terms"):
            self.assertIn(expected, cats)
        # per-paragraph contrastive > 1 detected
        self.assertTrue(rep["metrics"]["contrastive"]["paragraphs_over_1"])

    def test_slop_ko_fail_with_all_categories(self):
        rep = lint_file("slop_sample_ko.md")
        self.assertEqual(rep["status"], "FAIL")
        self.assertGreater(rep["error_count"], 10)
        cats = categories(rep, "error")
        for expected in ("banned_terms", "contrastive", "hedge", "burstiness",
                         "cut_last_sentence", "workspace_terms"):
            self.assertIn(expected, cats)
        # Korean specific detections
        hits = {h["key"]: h for h in rep["metrics"]["banned_terms"]["hits"]}
        self.assertTrue(hits["분석을_수행"]["exceeded"])
        self.assertTrue(hits["결론적으로"]["exceeded"])
        self.assertTrue(hits["요약하자면"]["exceeded"])
        self.assertTrue(hits["살펴보았다"]["exceeded"])
        self.assertTrue(hits["ko_jeok"]["exceeded"])
        self.assertTrue(hits["su_can_run"]["exceeded"])
        self.assertGreaterEqual(hits["su_can_run"]["longest_run"], 3)

    def test_slop_en_banned_caps(self):
        rep = lint_file("slop_sample_en.md")
        hits = {h["key"]: h for h in rep["metrics"]["banned_terms"]["hits"]}
        for key in ("delve", "tapestry", "multifaceted", "it_is_important_to_note",
                    "in_summary", "shed_light_on", "pivotal", "notably", "underscore"):
            self.assertTrue(hits[key]["exceeded"], key)
            self.assertIsNone(hits[key]["cap"], key)
        for key in ("crucial", "comprehensive", "landscape", "robust", "overall"):
            self.assertTrue(hits[key]["exceeded"], key)
            self.assertIsNotNone(hits[key]["cap"], key)

    def test_cut_last_sentence_list_flags_and_prints(self):
        rep = lint_file("slop_sample_en.md")
        flagged = [e for e in rep["last_sentences"] if e["flagged"]]
        self.assertEqual(len(flagged), 4)
        self.assertEqual(rep["metrics"]["cut_last_sentence"]["flagged"], 4)
        self.assertTrue(any("summary_connector" in e["patterns"] for e in flagged))
        self.assertTrue(any("future_work" in e["patterns"] for e in flagged))
        txt = sl.format_report(rep)
        self.assertIn("문단 마지막 문장 리스트", txt)
        self.assertIn("⚑", txt)

    def test_ko_cut_last_flags_conclusion_connector(self):
        rep = lint_file("slop_sample_ko.md")
        flagged = [e for e in rep["last_sentences"] if e["flagged"]]
        texts = " ".join(e["text"] for e in flagged)
        self.assertIn("결론적으로", texts)


class TestMasking(unittest.TestCase):
    def test_masking_preserves_length(self):
        for name in ("masking_sample.md", "sample.tex", "good_sample_en.md", "slop_sample_ko.md"):
            text = (FIX / name).read_text(encoding="utf-8")
            masked = sl.mask_text(text, Path(name).suffix)
            self.assertEqual(len(masked), len(text), name)

    def test_markdown_mask_removes_math_code_table_quote(self):
        rep = lint_file("masking_sample.md")
        self.assertEqual(rep["status"], "PASS")
        self.assertEqual(rep["error_count"], 0)
        self.assertEqual(rep["metrics"]["banned_terms"]["total_occurrences"], 0)
        self.assertEqual(rep["metrics"]["workspace_terms"]["count"], 0)
        self.assertEqual(rep["metrics"]["contrastive"]["total"], 0)
        self.assertEqual(rep["metrics"]["hedge"]["count"], 0)
        # only the three real prose paragraphs are counted
        self.assertEqual(rep["meta"]["paragraphs"], 3)

    def test_tex_math_and_comment_masked_but_text_detected(self):
        rep = lint_file("sample.tex")
        self.assertEqual(rep["status"], "FAIL")
        msgs = " ".join(f["message"] for f in rep["findings"])
        self.assertIn("pivotal", msgs)
        self.assertEqual(rep["metrics"]["workspace_terms"]["count"], 0)
        hits = {h["key"]: h for h in rep["metrics"]["banned_terms"]["hits"]}
        # delve / 결론적으로 / 원장 only appear inside math -> masked
        self.assertNotIn("delve", hits)
        self.assertNotIn("결론적으로", hits)
        self.assertEqual(rep["meta"]["sections"], 2)
        titles = [s["title"] for s in rep["sections"]]
        self.assertEqual(titles, ["Introduction", "Method"])


class TestSpecificDetectors(unittest.TestCase):
    def test_contrastive_not_double_counted(self):
        text = "The result is not a simple sum, but a weighted average of the two readings."
        rep = sl.lint_text(text, ".md")
        self.assertEqual(rep["metrics"]["contrastive"]["total"], 1)

    def test_contrastive_per_paragraph_fails_at_two(self):
        text = ("The first reading is not noise, but signal. "
                "The second reading is not signal, but noise.")
        rep = sl.lint_text(text, ".md")
        self.assertIn("contrastive", categories(rep, "error"))

    def test_ppeonman_anira_not_counted(self):
        text = "이 결과는 이론적으로 뿐만 아니라 실험적으로도 확인되었다. 측정값은 예측과 달랐다."
        rep = sl.lint_text(text, ".md")
        self.assertEqual(rep["metrics"]["contrastive"]["total"], 0)

    def test_ko_anira_counted(self):
        text = "이것은 단순한 오류가 아니라 측정 절차의 문제이다. 값은 달라지지 않았다."
        rep = sl.lint_text(text, ".md")
        self.assertEqual(rep["metrics"]["contrastive"]["total"], 1)

    def test_jeok_whitelist_mokjeok(self):
        text = "이 논문의 목적인 방법을 밝히는 것이다. 그래서 측정을 다시 했다."
        rep = sl.lint_text(text, ".md")
        hits = {h["key"]: h for h in rep["metrics"]["banned_terms"]["hits"]}
        self.assertEqual(hits.get("ko_jeok", {}).get("count", 0), 0)

    def test_jeok_overuse_flagged(self):
        text = ("체계적인 절차가 효과적으로 작동한다. 포괄적인 검토가 본질적인 개선을 만든다. "
                "다양한 조건을 지속적으로 관찰했다. 결과는 분명했다.")
        rep = sl.lint_text(text, ".md")
        hits = {h["key"]: h for h in rep["metrics"]["banned_terms"]["hits"]}
        self.assertTrue(hits["ko_jeok"]["exceeded"])
        self.assertGreaterEqual(hits["ko_jeok"]["count"], 4)

    def test_su_can_run_two_is_warn_three_is_error(self):
        two = ("우리는 이 값을 측정할 수 있다. 다음 단계로 넘어갈 수 있다. "
               "결과는 표에 적었다. 마지막 확인은 내일 한다.")
        rep2 = sl.lint_text(two, ".md")
        self.assertNotIn("banned_terms", categories(rep2, "error"))
        three = ("우리는 이 값을 측정할 수 있다. 다음 단계로 넘어갈 수 있다. "
                 "표본을 늘려 다시 확인할 수 있다. 결과는 표에 적었다.")
        rep3 = sl.lint_text(three, ".md")
        hits = {h["key"]: h for h in rep3["metrics"]["banned_terms"]["hits"]}
        self.assertTrue(hits["su_can_run"]["exceeded"])
        self.assertEqual(hits["su_can_run"]["longest_run"], 3)

    def test_hedge_ratio_thresholds(self):
        good = ("We measured the film at 412 nm. The absorbance fell by 0.53 in 40 s. "
                "Three batches gave the same slope. We stopped the run after ten minutes.")
        rep_good = sl.lint_text(good, ".md")
        self.assertEqual(rep_good["metrics"]["hedge"]["count"], 0)
        slop = ("The result may possibly suggest a change. This could likely appear in other films. "
                "It might perhaps seem small. The trend may seem weak.")
        rep_slop = sl.lint_text(slop, ".md")
        self.assertGreater(rep_slop["metrics"]["hedge"]["ratio"], sl.THRESHOLDS["hedge_fail"])
        self.assertIn("hedge", categories(rep_slop, "error"))

    def test_flat_burstiness_detected(self):
        para = ("Alpha beta gamma delta epsilon zeta eta theta. "
                "Alpha beta gamma delta epsilon zeta eta theta. "
                "Alpha beta gamma delta epsilon zeta eta theta. ")
        text = "\n\n".join([para * 2] * 4)
        rep = sl.lint_text(text, ".md")
        self.assertIn("burstiness", categories(rep, "error"))
        self.assertGreaterEqual(rep["metrics"]["burstiness"]["similar_paragraph_run"]["longest"], 4)

    def test_varied_burstiness_not_flagged(self):
        text = ("Short one. " + "This sentence carries many more words than the first one does, "
                "and it keeps going with concrete numbers such as 12 mm and 3 mm. " + "End.\n\n"
                "A second paragraph starts here with a moderate length. Then it stops abruptly.\n\n"
                "The third paragraph runs much longer than the other two because it reports the full "
                "procedure: we heated the plate to 60 C, waited 15 min, dried it with argon, weighed "
                "the residue twice, and compared both readings with the balance log from the previous "
                "day. The difference was 0.04 mg, which sits inside the stated tolerance of the scale.\n\n"
                "Final note: 4 C.")
        rep = sl.lint_text(text, ".md")
        self.assertNotIn("burstiness", categories(rep, "error"))

    def test_workspace_terms_force_zero_and_allow(self):
        text = ("The gate opened at noon and the receipt stayed in the ledger. "
                "결과는 판정 기준을 통과해 원장에 남았다.")
        rep = sl.lint_text(text, ".md")
        ws = rep["metrics"]["workspace_terms"]
        terms = {h["term"] for h in ws["hits"]}
        self.assertTrue({"gate", "receipt", "ledger", "판정", "원장"} <= terms)
        self.assertIn("workspace_terms", categories(rep, "error"))
        rep2 = sl.lint_text(text, ".md", allow_terms=["판정", "gate"])
        terms2 = {h["term"] for h in rep2["metrics"]["workspace_terms"]["hits"]}
        self.assertNotIn("판정", terms2)
        self.assertNotIn("gate", terms2)
        self.assertTrue({"receipt", "ledger", "원장"} <= terms2)
        used = {a["term"] for a in rep2["metrics"]["workspace_terms"]["allowed_used"]}
        self.assertEqual(used, {"판정", "gate"})

    def test_outline_and_numbering(self):
        rep = lint_file("good_sample_en.md")
        self.assertEqual(len(rep["outline"]), 5)
        self.assertTrue(rep["outline"][0]["first_sentence"].startswith("At 14:20 on 3 March"))
        self.assertEqual([o["paragraph"] for o in rep["outline"]], [1, 2, 3, 4, 5])
        self.assertTrue(all(o["section"] == "Reaction of the heme film with sodium dithionite"
                            for o in rep["outline"]))
        md = sl.format_outline_md(rep)
        self.assertIn("1. At 14:20 on 3 March", md)
        txt = sl.format_report(rep, show_outline=True)
        self.assertIn("Reverse Outline", txt)

    def test_language_detection(self):
        self.assertEqual(sl.detect_language("This is plain English text."), "en")
        self.assertEqual(sl.detect_language("이 문장은 한국어로만 쓰였다."), "ko")
        mixed = sl.detect_language("이 문장은 mostly Korean 이지만 English words 가 많이 섞여 있다." * 3)
        self.assertIn(mixed, ("ko", "mixed"))

    def test_abbreviation_not_split(self):
        text = "We follow Hooker et al. (2019) in the control, e.g. 3 of 305 moves."
        spans = sl.sentence_spans(text)
        self.assertEqual(len(spans), 1)

    def test_contextual_paragraphs_skip_list_and_caption(self):
        text = ("# Title\n\n"
                "- item one is not X, but Y and not A, but B\n"
                "- item two is not C, but D and not E, but F\n\n"
                "**Table 1.** Summary of the not X, but Y counts.\n\n"
                "A real paragraph reports 4 of 5 readings. The sixth reading was lost.")
        rep = sl.lint_text(text, ".md")
        self.assertEqual(rep["meta"]["paragraphs"], 1)
        self.assertEqual(rep["outline"][0]["first_sentence"].startswith("A real paragraph"), True)


class TestCLIAndJSON(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "slop_lint.py"), *args],
                              capture_output=True, text=True, cwd=str(ROOT))

    def test_strict_exit_codes(self):
        good = self.run_cli(str(FIX / "good_sample_en.md"), "--strict", "--quiet")
        self.assertEqual(good.returncode, 0, good.stderr)
        bad = self.run_cli(str(FIX / "slop_sample_ko.md"), "--strict", "--quiet")
        self.assertEqual(bad.returncode, 1)
        non_strict = self.run_cli(str(FIX / "slop_sample_ko.md"), "--quiet")
        self.assertEqual(non_strict.returncode, 0)

    def test_json_report_file(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "report.json"
            res = self.run_cli(str(FIX / "slop_sample_en.md"), "--quiet", "--json", str(out),
                               "--outline-file", str(Path(td) / "outline.md"))
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["tool"], "slop_lint.py")
            self.assertEqual(len(payload["files"]), 1)
            rep = payload["files"][0]
            for key in ("status", "metrics", "findings", "last_sentences", "outline"):
                self.assertIn(key, rep)
            self.assertEqual(rep["status"], "FAIL")
            outline_md = (Path(td) / "outline.md").read_text(encoding="utf-8")
            self.assertIn("# Reverse Outline", outline_md)

    def test_terminal_summary_contains_sections(self):
        res = self.run_cli(str(FIX / "slop_sample_en.md"), "--outline")
        self.assertIn("문단 마지막 문장 리스트", res.stdout)
        self.assertIn("Reverse Outline", res.stdout)
        self.assertIn("지표 요약", res.stdout)

    def test_bad_input_exit_2(self):
        res = self.run_cli(str(FIX / "does_not_exist.md"))
        self.assertEqual(res.returncode, 2)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.pdf"
            p.write_text("x", encoding="utf-8")
            res = self.run_cli(str(p))
            self.assertEqual(res.returncode, 2)


if __name__ == "__main__":
    unittest.main()
