"""Tests for the clean-room classical commentary taxonomy checklist."""
import json
import unittest

import c3x_commentary_taxonomy as tax
import c3x_why_ladder as ladder


class TaxonomyDefinitionTests(unittest.TestCase):
    def test_nine_categories_in_order(self):
        self.assertEqual(tax.TAXONOMY, (
            "material", "king_safety", "development", "center_control",
            "pawn_structure", "piece_activity", "prophylaxis", "tactical_motif",
            "book_exit_transition"))
        self.assertEqual(tax.CATEGORY_ORDER, tax.TAXONOMY)
        self.assertEqual(set(tax.CATEGORY_INFO), set(tax.TAXONOMY))
        self.assertEqual(set(tax.KEYWORDS), set(tax.TAXONOMY))

    def test_category_info_fields_and_ladder_tier_ids(self):
        for category in tax.TAXONOMY:
            info = tax.CATEGORY_INFO[category]
            self.assertTrue(info["label_ko"])
            self.assertIn("classical_concept", info)
            self.assertNotIn('"', info["classical_concept"])
            self.assertIn(info["why_ladder_tier"], ladder.TIER_ORDER)
            self.assertEqual(tax.why_ladder_tier_for(category), info["why_ladder_tier"])

    def test_category_schema_is_json_and_marks_order_only(self):
        schema = tax.category_schema()
        json.dumps(schema, allow_nan=False)
        self.assertEqual(schema["schema"], tax.SCHEMA)
        self.assertEqual(schema["taxonomy_version"], tax.TAXONOMY_VERSION)
        self.assertEqual(len(schema["categories"]), 9)
        self.assertIs(schema["tier_is_evidence_level"], False)
        self.assertIn("no text quoted", schema["note"])

    def test_unknown_category_and_bad_text_raise(self):
        with self.assertRaises(ValueError):
            tax.why_ladder_tier_for("opening_traps")
        with self.assertRaises(ValueError):
            tax.detect_categories(None)
        with self.assertRaises(ValueError):
            tax.classify_agreement("opening_traps", {})


class CategoryDetectionTests(unittest.TestCase):
    def test_korean_keywords(self):
        cases = {
            "material": "이 수는 기물 교환이 좋습니다.",
            "king_safety": "킹 안전이 걱정입니다.",
            "development": "나이트 전개가 빠릅니다.",
            "center_control": "중앙 장악이 확실합니다.",
            "pawn_structure": "폰 구조가 약해집니다.",
            "piece_activity": "기물 활동성이 높습니다.",
            "prophylaxis": "프로필락시스가 필요합니다.",
            "tactical_motif": "포크를 노립니다.",
            "book_exit_transition": "이론 이탈 이후가 중요합니다.",
        }
        for category, text in cases.items():
            tags = tax.detect_categories(text)
            self.assertIn(category, [t["category"] for t in tags], text)
            hit = next(t for t in tags if t["category"] == category)
            self.assertIn(hit["span"], text)

    def test_english_keywords(self):
        text = "King safety, center control and pawn structure matter; out of book now."
        found = {t["category"] for t in tax.detect_categories(text)}
        self.assertTrue({"king_safety", "center_control", "pawn_structure",
                         "book_exit_transition"} <= found)

    def test_neutral_text_has_no_tags(self):
        self.assertEqual(tax.detect_categories("오늘 날씨가 맑습니다."), [])
        self.assertEqual(tax.detect_categories(""), [])


class AgreementTests(unittest.TestCase):
    def test_material(self):
        self.assertEqual(tax.classify_agreement("material", {"material_delta_cp": 100})["status"], "agree")
        self.assertEqual(tax.classify_agreement("material", {"material_delta_cp": 0})["status"], "disagree")
        self.assertEqual(tax.classify_agreement("material", {})["status"], "unverified")

    def test_king_safety(self):
        self.assertEqual(tax.classify_agreement("king_safety", {"king_attackers": 2})["status"], "agree")
        self.assertEqual(tax.classify_agreement("king_safety", {"king_in_check": True})["status"], "agree")
        self.assertEqual(tax.classify_agreement(
            "king_safety", {"king_attackers": 0, "king_in_check": False})["status"], "disagree")
        self.assertEqual(tax.classify_agreement("king_safety", {})["status"], "unverified")

    def test_bool_categories(self):
        checks = [
            ("development", "develops", True, False),
            ("prophylaxis", "is_prophylactic", True, False),
        ]
        for category, key, yes, no in checks:
            self.assertEqual(tax.classify_agreement(category, {key: yes})["status"], "agree")
            self.assertEqual(tax.classify_agreement(category, {key: no})["status"], "disagree")
            self.assertEqual(tax.classify_agreement(category, {})["status"], "unverified")

    def test_list_categories(self):
        checks = [
            ("center_control", "center_squares_attacked", ["d4"]),
            ("pawn_structure", "pawn_structure_facts", ["doubled_c_pawns"]),
            ("piece_activity", "piece_activity_facts", ["rook_on_seventh"]),
            ("tactical_motif", "tactical_motifs", ["fork"]),
        ]
        for category, key, value in checks:
            self.assertEqual(tax.classify_agreement(category, {key: value})["status"], "agree")
            self.assertEqual(tax.classify_agreement(category, {key: []})["status"], "disagree")
            self.assertEqual(tax.classify_agreement(category, {})["status"], "unverified")

    def test_book_exit_transition(self):
        self.assertEqual(tax.classify_agreement(
            "book_exit_transition", {"in_book_after": False})["status"], "agree")
        self.assertEqual(tax.classify_agreement(
            "book_exit_transition", {"in_book_after": True})["status"], "disagree")
        self.assertEqual(tax.classify_agreement("book_exit_transition", {})["status"], "unverified")

    def test_result_never_claims_evidence_level(self):
        for category in tax.TAXONOMY:
            result = tax.classify_agreement(category, {})
            self.assertIs(result["tier_is_evidence_level"], False)
            self.assertIn(result["status"], ("agree", "disagree", "unverified"))
            self.assertEqual(result["why_ladder_tier"], tax.CATEGORY_INFO[category]["why_ladder_tier"])

    def test_bad_evidence_types_raise(self):
        with self.assertRaises(ValueError):
            tax.classify_agreement("development", {"develops": "yes"})
        with self.assertRaises(ValueError):
            tax.classify_agreement("center_control", {"center_squares_attacked": "d4"})
        with self.assertRaises(ValueError):
            tax.classify_agreement("book_exit_transition", {"in_book_after": "no"})
        with self.assertRaises(ValueError):
            tax.classify_agreement("material", [])


class AuditTests(unittest.TestCase):
    def test_audit_flags_disagreeing_categories(self):
        text = "기물 이득이 있습니다. 킹 안전이 위험합니다. 중앙 장악은 없습니다."
        evidence = {"material_delta_cp": 100, "king_attackers": 0, "king_in_check": False,
                    "center_squares_attacked": []}
        audit = tax.audit_commentary(text, evidence)
        json.dumps(audit, allow_nan=False)
        self.assertEqual(audit["schema"], tax.AUDIT_SCHEMA)
        self.assertEqual(audit["counts"], {"total": 3, "agree": 1, "disagree": 2, "unverified": 0})
        self.assertEqual(audit["flagged"], ["king_safety", "center_control"])
        self.assertIs(audit["tier_is_evidence_level"], False)
        self.assertEqual([r["category"] for r in audit["results"]],
                         ["material", "king_safety", "center_control"])

    def test_audit_unverified_claim_is_not_flagged(self):
        audit = tax.audit_commentary("기물 교환이 유리합니다.", {})
        self.assertEqual(audit["counts"], {"total": 1, "agree": 0, "disagree": 0, "unverified": 1})
        self.assertEqual(audit["flagged"], [])

    def test_audit_without_tags(self):
        audit = tax.audit_commentary("오늘 날씨가 맑습니다.", {"material_delta_cp": 100})
        self.assertEqual(audit["counts"]["total"], 0)
        self.assertEqual(audit["results"], [])
        self.assertEqual(audit["flagged"], [])


if __name__ == "__main__":
    unittest.main()
