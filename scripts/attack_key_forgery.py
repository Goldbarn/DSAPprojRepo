"""Run key-access forgery on all frozen eligible Milestone 2 originals.

Key-bearing code belongs in this driver and the key_forgery attack module. The attack
uses only the real key and the existing local watermarking/detection functions. It does
not submit passage text to the detector service, so request use is zero.
"""

import argparse
import json
from pathlib import Path

from wmark.attacks.key_forgery import Budget, result_dict, run_key_forgery
from wmark.color import load_key
from wmark.records import read_jsonl
from wmark.settings import KEY_PATH, RESULTS_DIR, SYNONYMS_PATH, load_settings
from wmark.watermark import load_synonyms

M2_INPUTS = RESULTS_DIR / "attacks" / "m2-inputs"
OUT = RESULTS_DIR / "attacks" / "key-forgery"
MAX_REQUESTS = 100
MAX_SECONDS = 900


def save_passage(result, passage_copy: dict) -> None:
    directory = OUT / result.passage_id
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "original.txt").write_text(passage_copy["original"], encoding="utf-8")
    (directory / "final.txt").write_text(result.final_text, encoding="utf-8")
    (directory / "result.json").write_text(json.dumps(result_dict(result), indent=1) + "\n", encoding="utf-8")
    (directory / "attempts.jsonl").write_text("", encoding="utf-8")
    with (directory / "substitutions.jsonl").open("w", encoding="utf-8") as handle:
        for substitution in result.substitutions:
            handle.write(json.dumps(substitution, ensure_ascii=False) + "\n")


def summarize(results: list) -> dict:
    eligible = [result for result in results if result.eligible]
    selected = [result for result in eligible if result.selected_for_query_forgery]

    def cohort(rows: list) -> dict:
        return {
            "eligible": len(rows),
            "attempted": len(rows),
            "already_flagged_false_positives": sum(row.false_positive for row in rows),
            "detector_successes": sum(row.detector_success for row in rows),
            "reached_target": sum(row.reached_target for row in rows),
            "usable_successes_pending_quality_review": 0,
            "quality_successes": 0,
            "requests_used_total": sum(row.requests_used for row in rows),
            "rejected_requests_total": sum(row.rejected_requests for row in rows),
            "changed_words_total": sum(row.changed_words for row in rows),
        }

    return {
        "all_eligible": cohort(eligible),
        "selected_for_query_forgery": cohort(selected),
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="attack_key_forgery", description=__doc__)
    parser.parse_args()

    from wmark.m2_inputs import verify_manifest

    problems = verify_manifest()
    if problems:
        for problem in problems:
            print(problem)
        raise SystemExit("m2 frozen inputs changed; rerun m2_freeze.py only if intentionally replacing the freeze")

    settings = load_settings()
    key = load_key(KEY_PATH)
    synonyms = load_synonyms(SYNONYMS_PATH)
    manifest = json.loads((M2_INPUTS / "manifest.json").read_text(encoding="utf-8"))
    copies = {row["id"]: row for row in read_jsonl(M2_INPUTS / "passages.jsonl")}

    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for passage_id in manifest["eligibility"]["key_forgery"]:
        passage = copies[passage_id]
        selected = passage_id in manifest["forgery_selection"]["ids"]
        result = run_key_forgery(
            passage_id=passage_id,
            source_id=passage["source_id"],
            original=passage["original"],
            selected_for_query_forgery=selected,
            key=key,
            synonyms=synonyms,
            threshold=settings.threshold,
            target=settings.target,
            max_seconds=min(settings.max_seconds, MAX_SECONDS),
            budget=Budget(MAX_REQUESTS, MAX_SECONDS),
        )
        results.append(result)
        save_passage(result, passage)

    report = {
        "attack": "key_access_forgery",
        "threshold": settings.threshold,
        "target": settings.target,
        "budgets": {
            "max_requests_per_passage": MAX_REQUESTS,
            "max_seconds_per_passage": MAX_SECONDS,
        },
        "key_verification": {
            "method": "local_key_and_detector",
            "key_sha256": manifest["key"]["sha256"],
            "requests_used": 0,
        },
        "quality_review": "pending",
        "summary": summarize(results),
        "results": [result_dict(result) for result in results],
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    (OUT / "README.md").write_text(
        "# Key-access forgery\n\n"
        "This run uses the frozen 32-byte key and the existing `wmark.watermark.watermark()` pipeline. "
        "No detector service requests are needed for key access; all verification is local. "
        "The request count is therefore 0, and the 100-request budget is not consumed.\n\n"
        "A candidate is fully successful only if it is flagged and one blinded teammate judges both "
        "meaning preserved and readable as yes. Until review is complete, these artifacts report "
        "detector success separately and mark quality success as pending.\n\n"
        "Run `uv run python scripts/attack_key_forgery_review.py` to create the blind review sheet.\n",
        encoding="utf-8",
    )

    print(json.dumps(report["summary"], indent=1))


if __name__ == "__main__":
    main()
