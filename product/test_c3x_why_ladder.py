"""Tests for the topic-pinned six-tier explanation ladder (clean-room)."""
import copy
import unittest

import c3x_why_ladder as wl
from c3x_why_ladder import (SCHEMA, SUGGESTED_NEXT, TIER_ORDER, TOPICS, R25_EVIDENCE_LEVELS,
                            advance, assert_topic, new_state, next_step, set_check_deferred,
                            set_evidence_level, validate_state)


class WhyLadderTests(unittest.TestCase):
    def test_new_state_contract_and_topic_validation(self):
        state = new_state("MAIN_PLAN", focus_move="g1f3", r25_level="NATIVE_SEARCH_OBSERVATION")
        self.assertEqual(state["schema"], SCHEMA)
        self.assertEqual(state["root_topic"], "MAIN_PLAN")
        self.assertEqual(state["explained_tiers"], [])
        self.assertFalse(state["why_exhausted"])
        self.assertEqual(state["next_tier"], TIER_ORDER[0])
        self.assertIsNone(state["suggested_next"])
        self.assertEqual(state["why_streak"], 0)
        self.assertFalse(state["tier_is_evidence_level"])
        self.assertEqual(state["r25_level"], "NATIVE_SEARCH_OBSERVATION")
        self.assertTrue(validate_state(state))
        with self.assertRaises(ValueError):
            new_state("NOT_A_TOPIC")
        with self.assertRaises(ValueError):
            new_state("MAIN_PLAN", r25_level="MADE_UP_LEVEL")

    def test_full_six_tier_progression_and_exhaustion(self):
        state = new_state("THREATS")
        seen = []
        for i in range(len(TIER_ORDER)):
            step = next_step(state)
            self.assertEqual(step["tier"], TIER_ORDER[i])
            self.assertEqual(step["topic"], "THREATS")
            self.assertFalse(step["why_exhausted"])
            state = advance(state, explanation=f"tier {i}", checked_predicates=[f"p{i}"])
            seen.append(state["explained_tiers"][-1])
            self.assertEqual(state["why_streak"], i + 1)
            self.assertEqual(state["root_topic"], "THREATS")
        self.assertEqual(tuple(seen), TIER_ORDER)
        self.assertEqual(state["explained_tiers"], list(TIER_ORDER))
        self.assertTrue(state["why_exhausted"])
        self.assertIsNone(state["next_tier"])
        self.assertIsNotNone(state["suggested_next"])
        self.assertEqual(state["suggested_next"], SUGGESTED_NEXT["THREATS"])
        self.assertEqual(state["suggested_next"]["suggested_topic"], "KING_SAFETY")
        self.assertIn(state["suggested_next"]["suggested_topic"], TOPICS)
        self.assertTrue(state["suggested_next"]["text"])
        self.assertEqual(state["last_step"]["tier"], "FIRST_PRINCIPLES_CCT")
        self.assertEqual(state["last_step"]["checked_predicates"], [f"p{len(TIER_ORDER) - 1}"])
        # exhausted: next_step reports exhaustion, advance is idempotent
        exhausted_step = next_step(state)
        self.assertIsNone(exhausted_step["tier"])
        self.assertTrue(exhausted_step["why_exhausted"])
        again = advance(state)
        self.assertEqual(again["explained_tiers"], state["explained_tiers"])
        self.assertEqual(again["why_exhausted"], True)
        self.assertEqual(again["why_streak"], len(TIER_ORDER))

    def test_topic_is_pinned(self):
        state = new_state("MAIN_PLAN")
        self.assertTrue(assert_topic(state, "MAIN_PLAN"))
        with self.assertRaises(ValueError):
            assert_topic(state, "TRADES")
        # advance takes no topic argument: the ladder cannot drift
        with self.assertRaises(TypeError):
            advance(state, topic="TRADES")
        cur = state
        for _ in range(len(TIER_ORDER)):
            cur = advance(cur)
            self.assertEqual(cur["root_topic"], "MAIN_PLAN")

    def test_check_deferred_overrides_tier1_mode_only(self):
        normal = new_state("KING_SAFETY")
        checked = new_state("KING_SAFETY", check_deferred=True)
        s_normal = next_step(normal)
        s_checked = next_step(checked)
        self.assertEqual(s_normal["tier"], "DIRECT_CAUSAL")
        self.assertEqual(s_normal["tier1_mode"], "direct_causal")
        self.assertEqual(s_checked["tier"], "DIRECT_CAUSAL")
        self.assertEqual(s_checked["tier1_mode"], "check_evasion")
        after = advance(checked)
        second = next_step(after)
        self.assertEqual(second["tier"], "COUNTERFACTUAL_PROOF")
        self.assertIsNone(second["tier1_mode"])
        # flag setters copy state instead of mutating it
        toggled = set_check_deferred(normal, True)
        self.assertFalse(normal["check_deferred"])
        self.assertTrue(toggled["check_deferred"])
        self.assertEqual(next_step(toggled)["tier1_mode"], "check_evasion")

    def test_separated_from_r25_evidence_level(self):
        self.assertFalse(wl.LADDER_IS_EVIDENCE_LEVEL)
        self.assertEqual(wl.EVIDENCE_GRADE_AUTHORITY, "R25")
        self.assertEqual(len(TIER_ORDER), 6)
        self.assertEqual(len(R25_EVIDENCE_LEVELS), 6)
        self.assertEqual(set(TIER_ORDER) & set(R25_EVIDENCE_LEVELS), set())
        state = new_state("BETTER_SIDE", r25_level="NATIVE_SEARCH_OBSERVATION")
        cur = state
        for _ in range(len(TIER_ORDER)):
            step = next_step(cur)
            self.assertFalse(step["tier_is_evidence_level"])
            self.assertEqual(step["evidence_grade"], "NATIVE_SEARCH_OBSERVATION")
            cur = advance(cur)
            self.assertEqual(cur["r25_level"], "NATIVE_SEARCH_OBSERVATION")
            self.assertFalse(cur["tier_is_evidence_level"])
        # walking all six tiers never upgrades the evidence grade
        self.assertEqual(cur["r25_level"], "NATIVE_SEARCH_OBSERVATION")
        self.assertTrue(cur["why_exhausted"])
        # same tier order regardless of the recorded evidence grade
        other = new_state("BETTER_SIDE", r25_level="HUMAN_UTILITY")
        a = new_state("BETTER_SIDE")
        for _ in range(len(TIER_ORDER)):
            a = advance(a)
            other = advance(other)
        self.assertEqual(a["explained_tiers"], other["explained_tiers"])
        # only the explicit R25 setter changes the recorded grade
        raised = set_evidence_level(a, "C3X_CAUSAL_CONTRAST")
        self.assertEqual(raised["r25_level"], "C3X_CAUSAL_CONTRAST")
        self.assertEqual(a["r25_level"], None)
        self.assertEqual(raised["explained_tiers"], a["explained_tiers"])

    def test_validate_state_rejects_tampering(self):
        good = advance(new_state("TRADES"))
        self.assertTrue(validate_state(good))
        bad_cases = []
        b = copy.deepcopy(good); b["explained_tiers"] = ["BOARD_GEOMETRY"]; bad_cases.append(b)
        b = copy.deepcopy(good); b["explained_tiers"] = ["DIRECT_CAUSAL", "DIRECT_CAUSAL"]; bad_cases.append(b)
        b = copy.deepcopy(good); b["explained_tiers"] = ["DIRECT_CAUSAL", "UNKNOWN"]; bad_cases.append(b)
        b = copy.deepcopy(good); b["why_streak"] = 5; bad_cases.append(b)
        b = copy.deepcopy(good); b["why_exhausted"] = True; bad_cases.append(b)
        b = copy.deepcopy(good); b["next_tier"] = "MASTER_PRINCIPLE"; bad_cases.append(b)
        b = copy.deepcopy(good); b["suggested_next"] = SUGGESTED_NEXT["TRADES"]; bad_cases.append(b)
        b = copy.deepcopy(good); b["r25_level"] = "TIER_6"; bad_cases.append(b)
        b = copy.deepcopy(good); b["tier_is_evidence_level"] = True; bad_cases.append(b)
        b = copy.deepcopy(good); b["root_topic"] = "NOPE"; bad_cases.append(b)
        b = copy.deepcopy(good); b["schema"] = "other"; bad_cases.append(b)
        for case in bad_cases:
            with self.assertRaises(ValueError):
                validate_state(case)

    def test_multiturn_no_repeat_no_overlap_deterministic(self):
        # small deterministic T-multiturn sweep: 13 topics x 20 clicks
        for topic in TOPICS:
            state_a = new_state(topic, focus_move="e2e4")
            state_b = new_state(topic, focus_move="e2e4")
            explained_seen = []
            for click in range(20):
                step_a = next_step(state_a)
                step_b = next_step(state_b)
                self.assertEqual(step_a, step_b)  # deterministic
                self.assertEqual(state_a, state_b)
                if step_a["tier"] is None:
                    self.assertTrue(step_a["why_exhausted"])
                    self.assertEqual(step_a["suggested_next"], SUGGESTED_NEXT[topic])
                    self.assertNotIn(step_a["suggested_next"]["suggested_topic"], (None,))
                else:
                    self.assertNotIn(step_a["tier"], explained_seen)  # no repetition
                    explained_seen.append(step_a["tier"])
                state_a = advance(state_a, explanation=f"click {click}")
                state_b = advance(state_b, explanation=f"click {click}")
                self.assertEqual(len(set(state_a["explained_tiers"])), len(state_a["explained_tiers"]))
                self.assertEqual(len(state_a["explained_tiers"]), len(explained_seen))
            self.assertEqual(explained_seen, list(TIER_ORDER))
            self.assertTrue(state_a["why_exhausted"])
            self.assertEqual(state_a["root_topic"], topic)
            self.assertEqual(state_a["why_streak"], len(TIER_ORDER))

    def test_immutability_of_inputs(self):
        state = new_state("ENDGAME", r25_level="LEGAL_VARIATION")
        snapshot = copy.deepcopy(state)
        advance(state, explanation="x", checked_predicates=["a"])
        next_step(state)
        set_check_deferred(state, True)
        set_evidence_level(state, "HUMAN_UTILITY")
        self.assertEqual(state, snapshot)


if __name__ == "__main__":
    unittest.main()
