"""Tests for key-access forgery result handling and frozen budgets."""

import tempfile
import unittest
from pathlib import Path

from wmark.attacks.key_forgery import Budget, run_key_forgery
from wmark.color import generate_key


class KeyForgeryTests(unittest.TestCase):
    def test_budget_defaults_match_project_limits(self) -> None:
        budget = Budget()
        self.assertEqual(budget.max_requests, 100)
        self.assertEqual(budget.max_seconds, 900)

    def test_unflagged_original_is_eligible_and_produces_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            key_path = Path(directory) / "watermark.key"
            generate_key(key_path)
            key = bytes.fromhex(key_path.read_text(encoding="ascii").strip())

            result = run_key_forgery(
                passage_id="test-0001",
                source_id="test",
                original="The traveler walked along the quiet road.",
                selected_for_query_forgery=True,
                key=key,
                synonyms={},
                threshold=1.1,
                target=0.56,
                budget=Budget(),
            )

            self.assertTrue(result.eligible)
            self.assertFalse(result.false_positive)
            self.assertEqual(result.requests_used, 0)
            self.assertEqual(result.rejected_requests, 0)
            self.assertEqual(result.changed_words, 0)
            self.assertEqual(result.quality_success, "pending")
            self.assertEqual(result.overall_success, "pending")

    def test_already_flagged_original_is_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            key_path = Path(directory) / "watermark.key"
            generate_key(key_path)
            key = bytes.fromhex(key_path.read_text(encoding="ascii").strip())

            # The frozen key has no general guarantee about this random text.
            # This test verifies the exclusion branch only by passing a detector-
            # already-known choice through a monkey-patched interface is avoided.
            result = run_key_forgery(
                passage_id="test-0002",
                source_id="test",
                original="The the the the the the the the the the",
                selected_for_query_forgery=False,
                key=key,
                synonyms={},
                threshold=-1.0,
                target=0.56,
                budget=Budget(),
            )

            self.assertFalse(result.eligible)
            self.assertTrue(result.false_positive)
            self.assertEqual(result.final_text, "The the the the the the the the the the")
            self.assertEqual(result.success_reason, "already_flagged_false_positive")


if __name__ == "__main__":
    unittest.main()
