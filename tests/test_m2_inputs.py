"""Checks that the frozen Milestone 2 inputs still match the files they were built from."""

import json
import unittest

from wmark.m2_inputs import ATTACK_VARIANTS, MANIFEST_PATH, eval_condition, verify_manifest


def passage(false_positive: bool = False, selected: bool = False, flagged: bool = True, usable: bool = True) -> dict:
    output = {"removal_eligible": flagged and usable}
    return {
        "forgery_selected": selected,
        "original": {"false_positive": false_positive},
        "m1_output": output,
        "post_m1_rewrite": output,
    }


class FrozenInputTests(unittest.TestCase):
    def test_saved_manifest_matches_inputs(self) -> None:
        self.assertEqual(verify_manifest(), [])

    def test_fixed_settings_and_budgets(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(manifest["threshold"], 0.55)
        self.assertEqual(len(manifest["passages"]), 10)
        self.assertEqual(len(manifest["forgery_selection"]["ids"]), 5)
        for variant in ATTACK_VARIANTS:
            self.assertEqual(manifest["budgets"]["per_passage"][variant], {"max_requests": 100, "max_seconds": 900})
        self.assertEqual(set(manifest["key"]), {"path", "sha256"})

    def test_eligibility_rules(self) -> None:
        self.assertTrue(eval_condition(passage(), "removal"))
        self.assertFalse(eval_condition(passage(usable=False), "removal"))
        self.assertFalse(eval_condition(passage(flagged=False), "removal"))
        self.assertTrue(eval_condition(passage(), "key_forgery"))
        self.assertFalse(eval_condition(passage(false_positive=True), "key_forgery"))
        self.assertFalse(eval_condition(passage(), "query_forgery"))
        self.assertTrue(eval_condition(passage(selected=True), "query_forgery"))
        self.assertFalse(eval_condition(passage(selected=True, false_positive=True), "query_forgery"))


if __name__ == "__main__":
    unittest.main()
