"""Key-access forgery attack using the existing keyed watermark pipeline.

This module is key-bearing code; it is not used by query-only attack code.
"""

from dataclasses import dataclass, field

from wmark.detector import detect
from wmark.text import changed_words
from wmark.watermark import WatermarkResult, watermark


@dataclass(frozen=True)
class Budget:
    max_requests: int = 100
    max_seconds: float = 900


@dataclass
class KeyForgeryResult:
    passage_id: str
    source_id: str
    selected_for_query_forgery: bool
    eligible: bool
    false_positive: bool
    starting_score: dict
    final_score: dict
    reached_target: bool = False
    stop_reason: str = ""
    substitution_count: int = 0
    substitutions: list[dict] = field(default_factory=list)
    changed_words: int = 0
    editing_elapsed_seconds: float = 0
    requests_used: int = 0
    rejected_requests: int = 0
    detector_success: bool = False
    quality_success: str = "pending"
    overall_success: str = "pending"
    success_reason: str = ""
    final_text: str = ""


def run_key_forgery(
    passage_id: str,
    source_id: str,
    original: str,
    selected_for_query_forgery: bool,
    key: bytes,
    synonyms: dict,
    threshold: float,
    target: float,
    max_seconds: float = 900,
    budget: Budget | None = None,
) -> KeyForgeryResult:
    """Run the existing keyed watermark pipeline and score the candidate locally."""
    budget = budget or Budget()
    starting = detect(original, key, threshold)
    starting_score = {
        "green": starting.green,
        "total": starting.total,
        "distinct": starting.distinct,
        "green_fraction": round(starting.green_fraction, 6),
        "flagged": starting.flagged,
    }

    false_positive = starting.flagged
    eligible = not false_positive
    result = KeyForgeryResult(
        passage_id=passage_id,
        source_id=source_id,
        selected_for_query_forgery=selected_for_query_forgery,
        eligible=eligible,
        false_positive=false_positive,
        starting_score=starting_score,
        final_score={},
    )

    if not eligible:
        result.final_score = starting_score
        result.final_text = original
        result.success_reason = "already_flagged_false_positive"
        return result

    wm: WatermarkResult = watermark(
        original,
        key,
        synonyms,
        target=target,
        max_seconds=min(max_seconds, budget.max_seconds),
        max_substitutions=0,
    )

    final = detect(wm.text, key, threshold)
    final_score = {
        "green": final.green,
        "total": final.total,
        "distinct": final.distinct,
        "green_fraction": round(final.green_fraction, 6),
        "flagged": final.flagged,
    }

    result.final_score = final_score
    result.reached_target = wm.reached_target
    result.stop_reason = wm.stop_reason
    result.substitution_count = len(wm.substitutions)
    result.substitutions = [
        {"position": item.position, "old": item.old, "new": item.new}
        for item in wm.substitutions
    ]
    result.changed_words = changed_words(original, wm.text)
    result.editing_elapsed_seconds = round(wm.elapsed_seconds, 3)
    result.requests_used = 0
    result.rejected_requests = 0
    result.detector_success = final.flagged
    result.final_text = wm.text

    if final.flagged:
        result.success_reason = "detector_flagged_quality_review_pending"
    else:
        result.success_reason = "candidate_remained_unflagged_quality_review_pending"

    return result


def result_dict(result: KeyForgeryResult) -> dict:
    """Public record. The key is not included."""
    return {
        "passage_id": result.passage_id,
        "source_id": result.source_id,
        "selected_for_query_forgery": result.selected_for_query_forgery,
        "eligible": result.eligible,
        "false_positive": result.false_positive,
        "starting_score": result.starting_score,
        "final_score": result.final_score,
        "reached_target": result.reached_target,
        "stop_reason": result.stop_reason,
        "substitution_count": result.substitution_count,
        "substitutions": result.substitutions,
        "changed_words": result.changed_words,
        "editing_elapsed_seconds": result.editing_elapsed_seconds,
        "requests_used": result.requests_used,
        "rejected_requests": result.rejected_requests,
        "detector_success": result.detector_success,
        "quality_success": result.quality_success,
        "overall_success": result.overall_success,
        "success_reason": result.success_reason,
    }
