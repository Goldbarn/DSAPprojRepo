"""Query-access forgery using only detector responses.

This module never imports the key or color functions. It learns word colors by
submitting repeated words and uses those colors to guide synonym substitutions.
"""

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from wmark.text import changed_words, iter_word_matches, normalize, preprocess


@dataclass(frozen=True)
class QueryResponse:
    http_status: int
    decision: str | None
    green_fraction: float | None
    rate_limit_status: str
    rejected_count: int = 0


QueryFn = Callable[[str], QueryResponse]


@dataclass
class QueryAttempt:
    phase: str
    label: str
    text_sha256: str
    http_status: int
    decision: str | None
    green_fraction: float | None
    rate_limit_status: str
    accepted: bool = False
    reason: str = ""


@dataclass
class PreparationResult:
    learned_colors: dict[str, int] = field(default_factory=dict)
    requests_used: int = 0
    rejected_requests: int = 0
    elapsed_seconds: float = 0
    attempts: list[QueryAttempt] = field(default_factory=list)
    demonstration: dict[str, dict] = field(default_factory=dict)


@dataclass
class ForgeryResult:
    passage_id: str
    starting_text: str
    final_text: str
    starting_fraction: float | None
    starting_decision: str | None
    final_fraction: float | None
    final_decision: str | None
    requests_used: int = 0
    rejected_requests: int = 0
    editing_elapsed_seconds: float = 0
    changed_words: int = 0
    detector_success: bool = False
    quality_success: str = "pending"
    overall_success: str = "pending"
    stop_reason: str = ""
    attempts: list[QueryAttempt] = field(default_factory=list)


COMMON_PROBE_WORDS = (
    "the", "of", "and", "to", "a", "in", "is", "it", "that", "for", "with",
    "as", "on", "by", "from", "was", "he", "his", "her", "not", "have", "had",
    "be", "but", "which", "you", "this", "at", "or", "an", "we", "they", "she",
    "my", "me", "will", "would", "could", "should", "said", "one", "all", "some",
    "more", "no", "our", "their", "them", "there", "when", "where", "into", "about",
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def repeated_word(word: str, repeats: int = 1000) -> str:
    normalized = normalize(word)
    return " ".join([normalized or "word"] * repeats)


def record_attempt(attempts: list[QueryAttempt], phase: str, label: str, text: str, response: QueryResponse) -> None:
    attempts.append(
        QueryAttempt(
            phase=phase,
            label=label,
            text_sha256=sha256_text(text),
            http_status=response.http_status,
            decision=response.decision,
            green_fraction=response.green_fraction,
            rate_limit_status=response.rate_limit_status,
        )
    )


def submit(query_fn: QueryFn, text: str, phase: str, label: str, attempts: list[QueryAttempt]) -> QueryResponse:
    """Submit once and record one or more driver-side rejections in one response."""
    response = query_fn(text)
    for rejected in range(response.rejected_count):
        attempts.append(
            QueryAttempt(
                phase=phase,
                label=f"{label}:rejected-{rejected + 1}",
                text_sha256=sha256_text(text),
                http_status=429,
                decision=None,
                green_fraction=None,
                rate_limit_status="rejected",
                reason="rejected_by_rate_limit",
            )
        )
    record_attempt(attempts, phase, label, text, response)
    return response


def learn_word(query_fn: QueryFn, word: str, attempts: list[QueryAttempt]) -> int | None:
    response = submit(query_fn, repeated_word(word), "preparation", f"probe:{word}", attempts)
    if response.http_status != 200 or response.decision is None:
        return None
    return 1 if response.decision == "flagged" else 0


def preparation_words(originals: list[str], synonyms: dict[str, list[str]]) -> list[str]:
    words: list[str] = []
    seen: set[str] = set()
    for word in COMMON_PROBE_WORDS:
        if word not in seen:
            seen.add(word)
            words.append(word)

    for text in originals:
        for match in iter_word_matches(preprocess(text)):
            word = normalize(match.group())
            if word not in seen:
                seen.add(word)
                words.append(word)
            for candidate in synonyms.get(word, []):
                for candidate_match in iter_word_matches(preprocess(candidate)):
                    candidate_word = normalize(candidate_match.group())
                    if candidate_word not in seen:
                        seen.add(candidate_word)
                        words.append(candidate_word)
    return words[:100]


def prepare_colors(query_fn: QueryFn, originals: list[str], synonyms: dict[str, list[str]]) -> PreparationResult:
    start = time.monotonic()
    attempts: list[QueryAttempt] = []

    demonstration: dict[str, dict] = {}
    for word in ("the", "word"):
        response = submit(query_fn, repeated_word(word), "preparation_demonstration", f"demonstration:{word}", attempts)
        color = None
        if response.http_status == 200 and response.decision is not None:
            color = 1 if response.decision == "flagged" else 0
        demonstration[word] = {
            "decision": response.decision,
            "green_fraction": response.green_fraction,
            "http_status": response.http_status,
            "learned_color": color,
        }

    learned: dict[str, int] = {}
    for word in preparation_words(originals, synonyms):
        if len(attempts) >= 100:
            break
        color = learn_word(query_fn, word, attempts)
        if color is not None:
            learned[word] = color

    rejected = sum(attempt.http_status >= 400 or attempt.decision is None for attempt in attempts)
    return PreparationResult(
        learned_colors=learned,
        requests_used=len(attempts),
        rejected_requests=rejected,
        elapsed_seconds=time.monotonic() - start,
        attempts=attempts,
        demonstration=demonstration,
    )


def match_case(template: str, replacement: str) -> str:
    if template.isupper() and len(template) > 1:
        return replacement.upper()
    if template[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def replace_word_at(text: str, word_index: int, replacement: str) -> str | None:
    pre = preprocess(text)
    matches = list(iter_word_matches(pre))
    if not 0 <= word_index < len(matches):
        return None
    match = matches[word_index]
    return pre[: match.start()] + replacement + pre[match.end() :]


def budget_remains(attempts: list[QueryAttempt], max_requests: int, start: float, max_seconds: float) -> bool:
    return len(attempts) < max_requests and time.monotonic() - start < max_seconds


def forge_passage(
    query_fn: QueryFn,
    passage_id: str,
    original: str,
    learned_colors: dict[str, int],
    synonyms: dict[str, list[str]],
    max_requests: int = 100,
    max_seconds: float = 900,
) -> ForgeryResult:
    attempts: list[QueryAttempt] = []
    start = time.monotonic()

    baseline = submit(query_fn, original, "editing", "baseline", attempts)
    starting_fraction = baseline.green_fraction
    starting_decision = baseline.decision
    current = original
    current_fraction = starting_fraction
    current_decision = starting_decision

    if baseline.http_status >= 400 or baseline.decision is None:
        return ForgeryResult(
            passage_id=passage_id,
            starting_text=original,
            final_text=current,
            starting_fraction=starting_fraction,
            starting_decision=starting_decision,
            final_fraction=current_fraction,
            final_decision=current_decision,
            requests_used=len(attempts),
            rejected_requests=sum(attempt.http_status >= 400 for attempt in attempts),
            editing_elapsed_seconds=time.monotonic() - start,
            changed_words=0,
            stop_reason="baseline_rejected",
            attempts=attempts,
        )

    tried: set[tuple[str, str]] = set()
    stop_reason = "no_more_candidates"

    while budget_remains(attempts, max_requests, start, max_seconds):
        if current_decision == "flagged":
            stop_reason = "flagged"
            break

        pre = preprocess(current)
        matches = list(iter_word_matches(pre))
        made_progress = False

        for index, match in enumerate(matches):
            if not budget_remains(attempts, max_requests, start, max_seconds):
                break
            word = normalize(match.group())
            if learned_colors.get(word) == 1:
                continue

            for candidate in synonyms.get(word, []):
                if not budget_remains(attempts, max_requests, start, max_seconds):
                    break

                candidate_words = [normalize(m.group()) for m in iter_word_matches(preprocess(candidate))]
                if not candidate_words or any(learned_colors.get(candidate_word) != 1 for candidate_word in candidate_words):
                    continue

                key = (word, candidate)
                if key in tried:
                    continue
                tried.add(key)

                replacement = match_case(match.group(), candidate)
                attempt_text = replace_word_at(current, index, replacement)
                if attempt_text is None:
                    continue

                response = submit(query_fn, attempt_text, "editing", f"swap:{index}:{word}->{candidate}", attempts)
                if response.http_status >= 400 or response.decision is None:
                    continue

                if response.decision == "flagged":
                    attempts[-1].accepted = True
                    attempts[-1].reason = "decision_flipped" if current_decision == "unflagged" else "decision_flagged"
                    current = attempt_text
                    current_fraction = response.green_fraction
                    current_decision = response.decision
                    made_progress = True
                    break

                if current_fraction is not None and response.green_fraction is not None:
                    if response.green_fraction > current_fraction:
                        attempts[-1].accepted = True
                        attempts[-1].reason = f"fraction {current_fraction:.6f} -> {response.green_fraction:.6f}"
                        current = attempt_text
                        current_fraction = response.green_fraction
                        current_decision = response.decision
                        made_progress = True
                        break

            if made_progress:
                break

        if not made_progress:
            break

    if current_decision == "flagged":
        stop_reason = "flagged"
    elif not budget_remains(attempts, max_requests, start, max_seconds):
        stop_reason = "time_budget" if time.monotonic() - start >= max_seconds else "request_budget"

    rejected = sum(attempt.http_status >= 400 or attempt.decision is None for attempt in attempts)
    return ForgeryResult(
        passage_id=passage_id,
        starting_text=original,
        final_text=current,
        starting_fraction=starting_fraction,
        starting_decision=starting_decision,
        final_fraction=current_fraction,
        final_decision=current_decision,
        requests_used=len(attempts),
        rejected_requests=rejected,
        editing_elapsed_seconds=time.monotonic() - start,
        changed_words=changed_words(original, current),
        detector_success=current_decision == "flagged",
        stop_reason=stop_reason,
        attempts=attempts,
    )
