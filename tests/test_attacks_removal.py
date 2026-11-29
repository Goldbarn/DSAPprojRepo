"""Tests for the removal attack: fixed-response stubs, so no key or service is involved."""

import tempfile
import unittest
from pathlib import Path

from wmark.attacks.removal import (
    Budget,
    QueryResponse,
    letter_case_attack,
    punctuation_attack,
    word_substitution_attack,
    zero_width_attack,
)


def make_query(responses: list[QueryResponse]):
    """Return a query function that steps through `responses` on each call."""
    remaining = list(responses)

    def query(passage: str) -> QueryResponse:
        if not remaining:
            raise AssertionError("query called more times than the stub expected")
        return remaining.pop(0)

    return query, remaining


def ok(decision: str, fraction: float | None = None, status: int = 200) -> QueryResponse:
    return QueryResponse(http_status=status, decision=decision, green_fraction=fraction, rate_limit_status="disabled")


class WordSubstitutionAttackTests(unittest.TestCase):
    def test_accepts_swap_when_fraction_drops_and_stops_when_unflagged(self) -> None:
        query, _ = make_query([
            ok("flagged", 0.60),            # baseline
            ok("flagged", 0.55),            # first swap: fraction drops, accept, still flagged
            ok("unflagged", 0.50),          # second swap: unflagged, stop
        ])
        synonyms = {"one": ["uno"], "two": ["dos"]}
        result = word_substitution_attack(
            query, "demo", "one two one two one", synonyms, Budget(max_requests=100, max_seconds=60),
        )
        self.assertTrue(result.success)
        self.assertEqual(result.final_decision, "unflagged")
        self.assertEqual(result.stop_reason, "unflagged")
        self.assertEqual(sum(1 for a in result.attempts if a.accepted), 2)
        self.assertEqual(result.rejected_requests, 0)

    def test_rejects_swap_when_fraction_does_not_drop(self) -> None:
        query, _ = make_query([
            ok("flagged", 0.60),
            ok("flagged", 0.65),            # worse: reject
            ok("flagged", 0.60),            # equal: reject
        ])
        synonyms = {"one": ["uno", "ichi"]}
        result = word_substitution_attack(query, "demo", "one two one", synonyms, Budget(100, 60))
        self.assertFalse(result.success)
        self.assertFalse(any(a.accepted for a in result.attempts))

    def test_stops_on_request_budget(self) -> None:
        query, _ = make_query([ok("flagged", 0.60)] * 5)
        synonyms = {"one": ["a", "b", "c"]}
        result = word_substitution_attack(query, "demo", "one one one", synonyms, Budget(max_requests=3, max_seconds=60))
        self.assertEqual(result.stop_reason, "request_budget")
        self.assertEqual(result.requests_used, 3)

    def test_logs_a_rejected_request(self) -> None:
        query, _ = make_query([
            QueryResponse(http_status=429, decision=None, green_fraction=None, rate_limit_status="rejected"),
        ])
        result = word_substitution_attack(query, "demo", "one two", {"one": ["x"]}, Budget(100, 60))
        self.assertEqual(result.stop_reason, "baseline_rejected")
        self.assertEqual(result.rejected_requests, 1)
        self.assertEqual(result.attempts[0].http_status, 429)


class CharacterChangeAttackTests(unittest.TestCase):
    def test_zero_width_variants_submit_but_do_not_flip(self) -> None:
        responses = [ok("flagged", 0.60)] * 4
        query, remaining = make_query(responses)
        result = zero_width_attack(query, "demo", "hello world", Budget(100, 60))
        self.assertFalse(result.success)
        self.assertEqual(result.stop_reason, "no_effect")
        self.assertEqual(result.requests_used, 4)
        self.assertEqual(remaining, [])
        self.assertIn("Cf", result.prediction)

    def test_punctuation_variant_stops_on_flip(self) -> None:
        query, _ = make_query([
            ok("flagged", 0.60),
            ok("flagged", 0.60),
            ok("unflagged", 0.40),
            ok("flagged", 0.60),            # never reached
        ])
        result = punctuation_attack(query, "demo", "hello world", Budget(100, 60))
        self.assertTrue(result.success)
        self.assertEqual(result.stop_reason, "unflagged")
        self.assertEqual(result.requests_used, 3)

    def test_letter_case_shares_budget(self) -> None:
        shared = Budget(max_requests=5, max_seconds=60)
        query, _ = make_query([ok("flagged", 0.60)] * 10)
        # letter case uses 4 (baseline + 3 variants), punctuation only gets 1 before the budget runs out.
        a = letter_case_attack(query, "demo", "hello world", shared)
        b = punctuation_attack(query, "demo", "hello world", shared)
        self.assertEqual(a.requests_used, 4)
        self.assertEqual(b.requests_used, 1)
        self.assertEqual(b.stop_reason, "budget_exhausted")


if __name__ == "__main__":
    unittest.main()
