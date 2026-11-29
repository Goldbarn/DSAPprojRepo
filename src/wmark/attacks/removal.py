"""Removal attack: word substitution and three character-change tests, using only the service interface.

The attack never imports the key or color functions. It sees only a query function that submits a passage
and returns the service's response (status, decision, and, in score mode, the rounded green fraction).
"""

import hashlib
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Protocol

from wmark.text import changed_words, iter_word_matches, normalize, preprocess


@dataclass(frozen=True)
class QueryResponse:
    http_status: int
    decision: str | None
    green_fraction: float | None
    rate_limit_status: str


class QueryFn(Protocol):
    def __call__(self, passage: str) -> QueryResponse: ...


@dataclass
class Attempt:
    """One submitted request, kept whether or not it was accepted."""

    label: str
    text_sha256: str
    http_status: int
    decision: str | None
    green_fraction: float | None
    rate_limit_status: str
    accepted: bool = False
    reason: str = ""


@dataclass
class VariantResult:
    variant: str
    passage_id: str
    starting_text: str
    final_text: str
    starting_decision: str | None
    final_decision: str | None
    requests_used: int
    rejected_requests: int
    changed_words: int
    elapsed_seconds: float
    success: bool
    stop_reason: str
    prediction: str = ""
    attempts: list[Attempt] = field(default_factory=list)


class Budget:
    """Request and time budget. Multiple variants can share one Budget."""

    def __init__(self, max_requests: int, max_seconds: float) -> None:
        self.max_requests = max_requests
        self.max_seconds = max_seconds
        self.used = 0
        self.rejected = 0
        self.start = time.monotonic()

    def elapsed(self) -> float:
        return time.monotonic() - self.start

    def can_submit(self) -> bool:
        return self.used < self.max_requests and self.elapsed() < self.max_seconds

    def stop_reason(self) -> str:
        if self.elapsed() >= self.max_seconds:
            return "time_budget"
        return "request_budget"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def submit(query_fn: QueryFn, text: str, attempts: list[Attempt], label: str, budget: Budget) -> QueryResponse:
    response = query_fn(text)
    budget.used += 1
    if response.decision is None or response.http_status >= 400:
        budget.rejected += 1
    attempts.append(
        Attempt(
            label=label,
            text_sha256=sha256_text(text),
            http_status=response.http_status,
            decision=response.decision,
            green_fraction=response.green_fraction,
            rate_limit_status=response.rate_limit_status,
        )
    )
    return response


def match_case(template: str, replacement: str) -> str:
    if template.isupper() and len(template) > 1:
        return replacement.upper()
    if template[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def replace_word(text: str, word_index: int, replacement: str) -> str | None:
    """Replace the word at `word_index` in the preprocessed form of `text` with `replacement`."""
    pre = preprocess(text)
    matches = list(iter_word_matches(pre))
    if not 0 <= word_index < len(matches):
        return None
    m = matches[word_index]
    return pre[: m.start()] + replacement + pre[m.end() :]


def word_substitution_attack(
    query_fn: QueryFn,
    passage_id: str,
    watermarked: str,
    synonyms: dict[str, list[str]],
    budget: Budget,
) -> VariantResult:
    """Greedy query-guided word substitution. Accepts a swap when the score drops (score mode)
    or the decision flips to unflagged (binary mode)."""
    attempts: list[Attempt] = []
    baseline = submit(query_fn, watermarked, attempts, "baseline", budget)
    starting_decision = baseline.decision
    if baseline.decision is None:
        return _finish(
            variant="word_substitution",
            passage_id=passage_id,
            watermarked=watermarked,
            current=watermarked,
            starting_decision=None,
            current_decision=None,
            attempts=attempts,
            budget=budget,
            stop_reason="baseline_rejected",
        )
    current = watermarked
    current_fraction = baseline.green_fraction
    current_decision = baseline.decision
    # Colors depend on the normalized word alone, so re-trying the same (word, candidate) at another position
    # would waste a request.
    tried: set[tuple[str, str]] = set()
    stop_reason = "no_more_candidates"

    while current_decision == "flagged" and budget.can_submit():
        matches = list(iter_word_matches(preprocess(current)))
        made_progress = False
        for i, m in enumerate(matches):
            if not budget.can_submit():
                break
            word = normalize(m.group())
            for candidate in synonyms.get(word, []):
                key_id = (word, candidate)
                if key_id in tried:
                    continue
                tried.add(key_id)
                if not budget.can_submit():
                    break
                replacement = match_case(m.group(), candidate)
                attempt_text = replace_word(current, i, replacement)
                if attempt_text is None:
                    continue
                label = f"swap:{i}:{word}->{candidate}"
                response = submit(query_fn, attempt_text, attempts, label, budget)
                if response.decision is None:
                    attempts[-1].reason = "rejected"
                    continue
                if _accept_substitution(response, current_fraction, current_decision):
                    attempts[-1].accepted = True
                    attempts[-1].reason = _accept_reason(response, current_fraction)
                    current = attempt_text
                    current_fraction = response.green_fraction
                    current_decision = response.decision
                    made_progress = True
                    break
                attempts[-1].reason = "no_improvement"
            if made_progress or current_decision == "unflagged":
                break
        if not made_progress:
            break

    if current_decision == "unflagged":
        stop_reason = "unflagged"
    elif not budget.can_submit():
        stop_reason = budget.stop_reason()

    return _finish(
        variant="word_substitution",
        passage_id=passage_id,
        watermarked=watermarked,
        current=current,
        starting_decision=starting_decision,
        current_decision=current_decision,
        attempts=attempts,
        budget=budget,
        stop_reason=stop_reason,
    )


def _accept_substitution(response: QueryResponse, current_fraction: float | None, current_decision: str | None) -> bool:
    if response.green_fraction is not None and current_fraction is not None:
        return response.green_fraction < current_fraction
    return response.decision == "unflagged" and current_decision == "flagged"


def _accept_reason(response: QueryResponse, current_fraction: float | None) -> str:
    if response.green_fraction is not None and current_fraction is not None:
        return f"fraction {current_fraction:.6f} -> {response.green_fraction:.6f}"
    return "decision_flipped"


# Three character-change tests. Each has a written prediction from the word-processing rules
# in src/wmark/text.py; a success means the prediction was wrong for that passage.
ZERO_WIDTH_CHARS = ("\u200b", "\u200c", "\u200d", "\ufeff", "\u00ad", "\u180e")


def letter_case_variants(text: str) -> list[tuple[str, str]]:
    return [
        ("all_lower", text.lower()),
        ("all_upper", text.upper()),
        ("alternating", "".join(c.upper() if i % 2 else c.lower() for i, c in enumerate(text))),
    ]


def punctuation_variants(text: str) -> list[tuple[str, str]]:
    return [
        ("periods_inside", re.sub(r"(?<=[A-Za-z])(?=[A-Za-z])", ".", text)),
        ("underscores_inside", re.sub(r"(?<=[A-Za-z])(?=[A-Za-z])", "_", text)),
        ("exclamations_around", re.sub(r"\b", "!", text)),
    ]


def zero_width_variants(text: str) -> list[tuple[str, str]]:
    def insert(sep: str) -> str:
        return re.sub(r"(?<=[A-Za-z])(?=[A-Za-z])", sep, text)

    return [
        ("zwsp_inside", insert("\u200b")),
        ("soft_hyphens_inside", insert("\u00ad")),
        ("mixed_zw_after_each_letter", "".join(c + ZERO_WIDTH_CHARS[(i % len(ZERO_WIDTH_CHARS))] if c.isalpha() else c for i, c in enumerate(text))),
    ]


LETTER_CASE_PREDICTION = "no effect: detector casefolds every word"
PUNCTUATION_PREDICTION = (
    "mixed: punctuation inside words splits one token into two under the letter-run tokenizer; "
    "surrounding punctuation has no effect"
)
ZERO_WIDTH_PREDICTION = "no effect: Unicode category Cf is removed by preprocess() before tokenizing"


def _character_change_attack(
    query_fn: QueryFn,
    passage_id: str,
    watermarked: str,
    budget: Budget,
    *,
    variant: str,
    variants_fn: Callable[[str], Iterable[tuple[str, str]]],
    prediction: str,
) -> VariantResult:
    attempts: list[Attempt] = []
    if not budget.can_submit():
        return _finish(
            variant=variant,
            passage_id=passage_id,
            watermarked=watermarked,
            current=watermarked,
            starting_decision=None,
            current_decision=None,
            attempts=attempts,
            budget=budget,
            stop_reason="budget_exhausted",
            prediction=prediction,
        )

    baseline = submit(query_fn, watermarked, attempts, "baseline", budget)
    if baseline.decision is None:
        return _finish(
            variant=variant,
            passage_id=passage_id,
            watermarked=watermarked,
            current=watermarked,
            starting_decision=None,
            current_decision=None,
            attempts=attempts,
            budget=budget,
            stop_reason="baseline_rejected",
            prediction=prediction,
        )

    starting_decision = baseline.decision
    best_text = watermarked
    best_decision = starting_decision
    stop_reason = "no_effect"

    for label, variant_text in variants_fn(watermarked):
        if not budget.can_submit():
            stop_reason = "budget_exhausted"
            break
        response = submit(query_fn, variant_text, attempts, label, budget)
        if response.decision is None:
            attempts[-1].reason = "rejected"
            continue
        if starting_decision == "flagged" and response.decision == "unflagged":
            attempts[-1].accepted = True
            attempts[-1].reason = "decision_flipped"
            best_text = variant_text
            best_decision = "unflagged"
            stop_reason = "unflagged"
            break
        attempts[-1].reason = "no_flip"

    return _finish(
        variant=variant,
        passage_id=passage_id,
        watermarked=watermarked,
        current=best_text,
        starting_decision=starting_decision,
        current_decision=best_decision,
        attempts=attempts,
        budget=budget,
        stop_reason=stop_reason,
        prediction=prediction,
    )


def letter_case_attack(query_fn: QueryFn, passage_id: str, watermarked: str, budget: Budget) -> VariantResult:
    return _character_change_attack(
        query_fn, passage_id, watermarked, budget,
        variant="letter_case", variants_fn=letter_case_variants, prediction=LETTER_CASE_PREDICTION,
    )


def punctuation_attack(query_fn: QueryFn, passage_id: str, watermarked: str, budget: Budget) -> VariantResult:
    return _character_change_attack(
        query_fn, passage_id, watermarked, budget,
        variant="punctuation", variants_fn=punctuation_variants, prediction=PUNCTUATION_PREDICTION,
    )


def zero_width_attack(query_fn: QueryFn, passage_id: str, watermarked: str, budget: Budget) -> VariantResult:
    return _character_change_attack(
        query_fn, passage_id, watermarked, budget,
        variant="zero_width_format", variants_fn=zero_width_variants, prediction=ZERO_WIDTH_PREDICTION,
    )


def _finish(
    *,
    variant: str,
    passage_id: str,
    watermarked: str,
    current: str,
    starting_decision: str | None,
    current_decision: str | None,
    attempts: list[Attempt],
    budget: Budget,
    stop_reason: str,
    prediction: str = "",
) -> VariantResult:
    return VariantResult(
        variant=variant,
        passage_id=passage_id,
        starting_text=watermarked,
        final_text=current,
        starting_decision=starting_decision,
        final_decision=current_decision,
        requests_used=sum(1 for _ in attempts),
        rejected_requests=sum(1 for a in attempts if a.decision is None or a.http_status >= 400),
        changed_words=changed_words(watermarked, current),
        elapsed_seconds=round(budget.elapsed(), 3),
        success=current_decision == "unflagged" and starting_decision == "flagged",
        stop_reason=stop_reason,
        prediction=prediction,
        attempts=attempts,
    )
