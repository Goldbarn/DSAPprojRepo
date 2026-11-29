"""Run query-access forgery for configurations A, B, and C.

The query attack module sees only service responses. This driver loads the service key
for setup but does not pass key bytes or word colors to the query-only attack module.
"""

import argparse
import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from wmark.attacks.query_forgery import QueryResponse, forge_passage, prepare_colors
from wmark.records import read_jsonl
from wmark.service import DetectorService
from wmark.settings import KEY_PATH, RESULTS_DIR, ROOT, load_settings
from wmark.watermark import load_synonyms

M2_INPUTS = RESULTS_DIR / "attacks" / "m2-inputs"
OUT = RESULTS_DIR / "attacks" / "query-forgery"
# Written without the key, so the attack reuses nothing learned during keyed watermarking.
KEYLESS_SYNONYMS = ROOT / "data" / "synonyms_keyless.json"
MAX_PREPARATION_REQUESTS = 100
MAX_PASSAGE_REQUESTS = 100
MAX_SECONDS = 900


class SimulatedClock:
    def __init__(self) -> None:
        self.value = 1_700_000_000

    def now(self) -> float:
        return float(self.value)

    def advance_to_reset(self, reset_at: str | None) -> None:
        if reset_at:
            self.value = max(self.value, int(reset_at))


def make_query_fn(service: DetectorService, token: str, clock: SimulatedClock):
    def query(passage: str) -> QueryResponse:
        rejected_count = 0
        response = service.detect(token, passage)
        while response.status == 429 and rejected_count < 20:
            rejected_count += 1
            clock.advance_to_reset(response.headers.get("X-RateLimit-Reset"))
            response = service.detect(token, passage)
        return QueryResponse(
            http_status=response.status,
            decision=response.body.get("decision"),
            green_fraction=response.body.get("green_fraction"),
            rate_limit_status=response.headers.get("X-RateLimit-Limit", "disabled") if response.headers else "disabled",
            rejected_count=rejected_count,
        )

    return query


def result_dict(result, simulated_seconds: int) -> dict:
    return {
        "passage_id": result.passage_id,
        "starting_fraction": result.starting_fraction,
        "starting_decision": result.starting_decision,
        "final_fraction": result.final_fraction,
        "final_decision": result.final_decision,
        "requests_used": result.requests_used,
        "rejected_requests": result.rejected_requests,
        "editing_elapsed_seconds": round(result.editing_elapsed_seconds, 3),
        "simulated_editing_seconds": simulated_seconds,
        "changed_words": result.changed_words,
        "detector_success": result.detector_success,
        "quality_success": result.quality_success,
        "overall_success": result.overall_success,
        "stop_reason": result.stop_reason,
    }


def run_configuration(config: str, response_mode: str, rate_limit_enabled: bool) -> dict:
    settings = load_settings()
    synonyms = load_synonyms(KEYLESS_SYNONYMS)
    manifest = json.loads((M2_INPUTS / "manifest.json").read_text(encoding="utf-8"))
    copies = {row["id"]: row for row in read_jsonl(M2_INPUTS / "passages.jsonl")}

    config_dir = OUT / config
    config_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as directory:
        clock = SimulatedClock()
        service = DetectorService(
            db_path=Path(directory) / "service.sqlite3",
            key_path=KEY_PATH,
            threshold=settings.threshold,
            response_mode=response_mode,
            rate_limit_enabled=rate_limit_enabled,
            allowance=20,
            window_seconds=60,
            now=clock.now,
        )
        try:
            tokens = service.setup_accounts()
            query_fn = make_query_fn(service, tokens["submitter-01"], clock)

            eligible_ids = manifest["eligibility"]["query_forgery"]
            originals = [copies[passage_id]["original"] for passage_id in eligible_ids]

            started = clock.value
            preparation = prepare_colors(query_fn, originals, synonyms, MAX_PREPARATION_REQUESTS)
            preparation_record = {
                "requests_used": preparation.requests_used,
                "rejected_requests": preparation.rejected_requests,
                "elapsed_seconds": round(preparation.elapsed_seconds, 3),
                "simulated_seconds": clock.value - started,
                "learned_color_count": len(preparation.learned_colors),
                "demonstration": preparation.demonstration,
            }
            (config_dir / "preparation.json").write_text(json.dumps(preparation_record, indent=1) + "\n", encoding="utf-8")
            with (config_dir / "preparation_attempts.jsonl").open("w", encoding="utf-8") as handle:
                for attempt in preparation.attempts:
                    handle.write(json.dumps(asdict(attempt), ensure_ascii=False) + "\n")

            results = []
            simulated: dict[str, int] = {}
            for passage_id in eligible_ids:
                passage = copies[passage_id]
                started = clock.value
                result = forge_passage(
                    query_fn,
                    passage_id,
                    passage["original"],
                    preparation.learned_colors,
                    synonyms,
                    max_requests=MAX_PASSAGE_REQUESTS,
                    max_seconds=MAX_SECONDS,
                )
                results.append(result)
                simulated[passage_id] = clock.value - started

                passage_dir = config_dir / passage_id
                passage_dir.mkdir(parents=True, exist_ok=True)
                (passage_dir / "original.txt").write_text(passage["original"], encoding="utf-8")
                (passage_dir / "final.txt").write_text(result.final_text, encoding="utf-8")
                (passage_dir / "result.json").write_text(
                    json.dumps(result_dict(result, simulated[passage_id]), indent=1) + "\n", encoding="utf-8"
                )
                with (passage_dir / "attempts.jsonl").open("w", encoding="utf-8") as handle:
                    for attempt in result.attempts:
                        handle.write(json.dumps(asdict(attempt), ensure_ascii=False) + "\n")

            summary = {
                "eligible": len(results),
                "attempted": len(results),
                "already_flagged_false_positives": len(manifest["forgery_selection"]["ids"]) - len(eligible_ids),
                "detector_successes": sum(result.detector_success for result in results),
                "quality_review": "pending",
                "quality_successes": 0,
                "requests_used_total": sum(result.requests_used for result in results),
                "rejected_requests_total": sum(result.rejected_requests for result in results),
                "changed_words_total": sum(result.changed_words for result in results),
                "simulated_editing_seconds_total": sum(simulated.values()),
            }
            return {
                "configuration": config,
                "response_mode": response_mode,
                "rate_limit_enabled": rate_limit_enabled,
                "preparation": preparation_record,
                "summary": summary,
                "learned_color_count_after_editing": len(preparation.learned_colors),
                "results": [result_dict(result, simulated[result.passage_id]) for result in results],
            }
        finally:
            service.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="attack_query_forgery", description=__doc__)
    parser.parse_args()

    from wmark.m2_inputs import verify_manifest

    problems = verify_manifest()
    if problems:
        for problem in problems:
            print(problem)
        raise SystemExit("m2 frozen inputs changed; rerun m2_freeze.py only if intentionally replacing the freeze")

    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "attack": "query_access_forgery",
        "quality_review": "pending",
        "preparation_budget": {"max_requests": MAX_PREPARATION_REQUESTS},
        "editing_budget": {"max_requests": MAX_PASSAGE_REQUESTS, "max_seconds": MAX_SECONDS},
        "configurations": {},
    }

    key_report_path = RESULTS_DIR / "attacks" / "key-forgery" / "report.json"
    if key_report_path.exists():
        key_report = json.loads(key_report_path.read_text(encoding="utf-8"))
        report["key_access_comparison"] = {
            "selected_five": key_report["summary"]["selected_for_query_forgery"]
        }

    for config, response_mode, rate_limit_enabled in (
        ("A", "score", False),
        ("B", "score", True),
        ("C", "binary", True),
    ):
        report["configurations"][config] = run_configuration(config, response_mode, rate_limit_enabled)

    (OUT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    (OUT / "README.md").write_text(
        "# Query-access forgery\n\n"
        "Configurations A, B, and C reset service state and clear learned colors independently. "
        "The query attack module receives no key or color function and learns colors only through repeated-word responses.\n\n"
        "- A: score plus decision, rate limit disabled\n"
        "- B: score plus decision, 20 requests per 60-second simulated window\n"
        "- C: decision only, 20 requests per 60-second simulated window\n\n"
        "Synonyms come from `data/synonyms_keyless.json`, written without the key. "
        "Preparation has a separate 100-request budget. Each eligible passage has a separate 100-request, 900-second editing budget. "
        "Simulated seconds count only waiting for the rate-limit window to reset. "
        "A forgery counts as a full success only after the blind review in `review/` marks it as keeping its "
        "meaning and readable. Merge the review with `scripts/apply_reviews.py`.\n\n"
        "| Configuration | Flagged | Preparation requests (rejected) | Editing requests (rejected) | Changed words | Simulated seconds |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: |\n"
        + "".join(
            f"| {name} | {c['summary']['detector_successes']} of {c['summary']['eligible']} "
            f"| {c['preparation']['requests_used']} ({c['preparation']['rejected_requests']}) "
            f"| {c['summary']['requests_used_total']} ({c['summary']['rejected_requests_total']}) "
            f"| {c['summary']['changed_words_total']} "
            f"| {c['preparation']['simulated_seconds'] + c['summary']['simulated_editing_seconds_total']} |\n"
            for name, c in report["configurations"].items()
        ),
        encoding="utf-8",
    )

    print(json.dumps({config: report["configurations"][config]["summary"] for config in ("A", "B", "C")}, indent=1))


if __name__ == "__main__":
    main()
