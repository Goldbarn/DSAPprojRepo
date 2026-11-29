"""Tests for query-access forgery attack code."""

import unittest

from wmark.attacks.query_forgery import QueryResponse, forge_passage, prepare_colors, repeated_word


class QueryForgeryTests(unittest.TestCase):
    def test_repeated_word_is_normalized_and_large(self) -> None:
        text = repeated_word("The")
        self.assertEqual(len(text.split()), 1000)
        self.assertTrue(all(word == "the" for word in text.split()))

    def test_preparation_learns_binary_colors(self) -> None:
        def query(text: str) -> QueryResponse:
            word = text.split()[0]
            return QueryResponse(
                http_status=200,
                decision="flagged" if word == "the" else "unflagged",
                green_fraction=1.0 if word == "the" else 0.0,
                rate_limit_status="disabled",
            )

        result = prepare_colors(query, ["the word"], {"the": ["word"]})
        self.assertEqual(result.learned_colors["the"], 1)
        self.assertEqual(result.learned_colors["word"], 0)
        self.assertIn("the", result.demonstration)

    def test_binary_edit_flags_after_learned_green_swap(self) -> None:
        def query(text: str) -> QueryResponse:
            flagged = "good" in text.lower()
            return QueryResponse(
                http_status=200,
                decision="flagged" if flagged else "unflagged",
                green_fraction=0.6 if flagged else 0.4,
                rate_limit_status="disabled",
            )

        result = forge_passage(
            query,
            "test-1",
            "This is the old story.",
            learned_colors={"this": 0, "old": 0, "story": 0, "good": 1, "is": 1, "the": 1},
            synonyms={"old": ["good"]},
        )
        self.assertTrue(result.detector_success)
        self.assertIn("good", result.final_text.lower())

    def test_binary_edit_probes_unknown_colors_without_scores(self) -> None:
        greens = {"good", "is"}

        def query(text: str) -> QueryResponse:
            words = text.lower().replace(".", "").split()
            if len(words) == 1000:
                return QueryResponse(200, "flagged" if words[0] in greens else "unflagged", None, "disabled")
            return QueryResponse(200, "flagged" if "good" in words else "unflagged", None, "disabled")

        learned: dict[str, int] = {}
        result = forge_passage(query, "test-4", "This is the old story.", learned, {"old": ["bad", "good"]})
        self.assertTrue(result.detector_success)
        self.assertIn("good", result.final_text.lower())
        self.assertEqual(learned, {"old": 0, "bad": 0, "good": 1})

    def test_result_remains_pending_for_quality_review(self) -> None:
        def query(text: str) -> QueryResponse:
            return QueryResponse(200, "unflagged", 0.4, "disabled")

        result = forge_passage(
            query,
            "test-2",
            "A passage stays unflagged.",
            learned_colors={"a": 0},
            synonyms={},
        )
        self.assertFalse(result.detector_success)
        self.assertEqual(result.quality_success, "pending")
        self.assertEqual(result.overall_success, "pending")

    def test_rejections_are_recorded(self) -> None:
        def query(text: str) -> QueryResponse:
            return QueryResponse(429, None, None, "rejected", rejected_count=1)

        result = forge_passage(
            query,
            "test-3",
            "A rate-limited passage.",
            learned_colors={},
            synonyms={},
        )
        self.assertEqual(result.stop_reason, "baseline_rejected")
        self.assertEqual(result.rejected_requests, 2)


if __name__ == "__main__":
    unittest.main()
