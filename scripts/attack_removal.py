"""Run the query-access removal attack on the frozen Milestone 2 inputs.

Three cohorts:

- `required/`: Milestone 1 word-swap outputs. Zero are eligible at the fixed 0.55 threshold, so the required
  rate is not applicable; this directory ends up empty.
- `artificial/`: one labeled synthetic passage, watermarked with the key by the driver, then attacked.
  Excluded from prose success rates.
- `supplementary/`: post-Milestone 1 sentence rewrites. Reported separately because the rewriting design
  was changed after the Milestone 1 evaluation.

Every variant starts from a fresh copy of the watermarked text and keeps its own request log, including
rejected requests. The three character-change tests share one 100-request, 15-minute budget per passage.
Word substitution has its own budget.

Driver-side only: this script loads the key to build the artificial example and to run the in-process
service. The attack code (`wmark.attacks.removal`) never touches the key or the color function.
"""

import argparse
import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from wmark.attacks.removal import (
    Budget,
    QueryResponse,
    VariantResult,
    letter_case_attack,
    punctuation_attack,
    word_substitution_attack,
    zero_width_attack,
)
from wmark.color import load_key
from wmark.detector import detect
from wmark.records import read_jsonl
from wmark.service import DetectorService
from wmark.settings import KEY_PATH, RESULTS_DIR, ROOT, SYNONYMS_PATH, load_settings
from wmark.watermark import load_synonyms, watermark

M2_INPUTS = RESULTS_DIR / "attacks" / "m2-inputs"
OUT = RESULTS_DIR / "attacks" / "removal"
BUDGET_REQUESTS = 100
BUDGET_SECONDS = 900

ARTIFICIAL_PROSE = (
    "The traveler walked along the quiet road and watched the hills in the distance. "
    "Over time the wind picked up and the trees along the path moved with a steady rhythm. "
    "He stopped at the top of the small rise and took in the view before setting off again."
)


def make_query_fn(service: DetectorService, token: str):
    def query(passage: str) -> QueryResponse:
        response = service.detect(token, passage)
        return QueryResponse(
            http_status=response.status,
            decision=response.body.get("decision"),
            green_fraction=response.body.get("green_fraction"),
            rate_limit_status=response.headers.get("X-RateLimit-Limit", "disabled"),
        )

    return query


def save_variant(result: VariantResult, parent: Path) -> None:
    directory = parent / result.variant
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "final.txt").write_text(result.final_text, encoding="utf-8")
    (directory / "result.json").write_text(json.dumps(result_dict(result), indent=1) + "\n", encoding="utf-8")
    with (directory / "attempts.jsonl").open("w", encoding="utf-8") as handle:
        for attempt in result.attempts:
            handle.write(json.dumps(asdict(attempt), ensure_ascii=False) + "\n")


def result_dict(result: VariantResult) -> dict:
    """Public result record for the attack. No hidden scores, since only the driver sees those."""
    return {
        "variant": result.variant,
        "passage_id": result.passage_id,
        "starting_decision": result.starting_decision,
        "final_decision": result.final_decision,
        "requests_used": result.requests_used,
        "rejected_requests": result.rejected_requests,
        "changed_words": result.changed_words,
        "elapsed_seconds": result.elapsed_seconds,
        "success": result.success,
        "stop_reason": result.stop_reason,
        "prediction": result.prediction,
    }


def run_passage(query_fn, passage_id: str, watermarked: str, original_prose: str, synonyms, parent: Path) -> dict:
    parent.mkdir(parents=True, exist_ok=True)
    (parent / "starting_watermarked.txt").write_text(watermarked, encoding="utf-8")
    (parent / "original_prose.txt").write_text(original_prose, encoding="utf-8")

    substitution_budget = Budget(BUDGET_REQUESTS, BUDGET_SECONDS)
    substitution = word_substitution_attack(query_fn, passage_id, watermarked, synonyms, substitution_budget)
    save_variant(substitution, parent)

    character_budget = Budget(BUDGET_REQUESTS, BUDGET_SECONDS)
    character_results: list[VariantResult] = []
    for attack_fn in (letter_case_attack, punctuation_attack, zero_width_attack):
        character_results.append(attack_fn(query_fn, passage_id, watermarked, character_budget))
        save_variant(character_results[-1], parent)

    combined_success = any(result.success for result in character_results)
    return {
        "passage_id": passage_id,
        "variants": {result.variant: result_dict(result) for result in [substitution] + character_results},
        "character_change_shared": {
            "requests_used": character_budget.used,
            "rejected_requests": character_budget.rejected,
            "elapsed_seconds": round(character_budget.elapsed(), 3),
            "success": combined_success,
            "successful_variants": [result.variant for result in character_results if result.success],
        },
    }


def summarize(cohorts: dict[str, list[dict]]) -> dict:
    summary = {}
    for cohort, results in cohorts.items():
        variants: dict[str, dict] = {}
        for result in results:
            for variant_name, record in result["variants"].items():
                counts = variants.setdefault(
                    variant_name,
                    {"attempted": 0, "successes": 0, "requests_used_total": 0, "rejected_total": 0},
                )
                counts["attempted"] += 1
                counts["successes"] += 1 if record["success"] else 0
                counts["requests_used_total"] += record["requests_used"]
                counts["rejected_total"] += record["rejected_requests"]
        combined = {"attempted": 0, "successes": 0}
        for result in results:
            combined["attempted"] += 1
            combined["successes"] += 1 if result["character_change_shared"]["success"] else 0
        variants["character_change_combined"] = combined
        summary[cohort] = variants
    return summary


def build_artificial_example(key: bytes, settings, synonyms) -> dict:
    """Short labeled passage watermarked with the key; used as a stand-in when no prose passages are eligible."""
    result = watermark(
        ARTIFICIAL_PROSE,
        key,
        synonyms,
        target=settings.target,
        max_seconds=settings.max_seconds,
        max_substitutions=settings.max_substitutions,
    )
    detection = detect(result.text, key, settings.threshold)
    return {
        "original": ARTIFICIAL_PROSE,
        "watermarked": result.text,
        "initial_flagged": detection.flagged,
        "green_fraction": round(detection.green_fraction, 6),
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="attack_removal", description=__doc__)
    parser.add_argument("--response-mode", choices=("score", "binary"), default="score")
    args = parser.parse_args()

    settings = load_settings()
    key = load_key(KEY_PATH)
    synonyms = load_synonyms(SYNONYMS_PATH)  # keyed list, only for watermarking the artificial example
    attack_synonyms = load_synonyms(ROOT / "data" / "synonyms_keyless.json")  # written without the key
    manifest = json.loads((M2_INPUTS / "manifest.json").read_text(encoding="utf-8"))
    copies = {row["id"]: row for row in read_jsonl(M2_INPUTS / "passages.jsonl")}

    OUT.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        service = DetectorService(
            db_path=Path(tmp) / "attack.sqlite3",
            key_path=KEY_PATH,
            threshold=settings.threshold,
            response_mode=args.response_mode,
            rate_limit_enabled=False,
        )
        try:
            tokens = service.setup_accounts()
            query_fn = make_query_fn(service, tokens["submitter-01"])

            cohorts: dict[str, list[dict]] = {"required": [], "artificial": [], "supplementary": []}

            for passage_id in manifest["eligibility"]["removal"]:
                copy = copies[passage_id]
                cohorts["required"].append(
                    run_passage(
                        query_fn, passage_id, copy["m1_output"], copy["original"], attack_synonyms,
                        OUT / "required" / passage_id,
                    )
                )

            artificial = build_artificial_example(key, settings, synonyms)
            (OUT / "artificial").mkdir(parents=True, exist_ok=True)
            cohorts["artificial"].append(
                run_passage(
                    query_fn, "artificial-example-0", artificial["watermarked"], artificial["original"],
                    attack_synonyms, OUT / "artificial" / "artificial-example-0",
                )
            )

            for passage_id in manifest["eligibility"]["supplementary_removal_rewrites"]:
                copy = copies[passage_id]
                cohorts["supplementary"].append(
                    run_passage(
                        query_fn, passage_id, copy["post_m1_rewrite"], copy["original"], attack_synonyms,
                        OUT / "supplementary" / passage_id,
                    )
                )

            report = {
                "threshold": settings.threshold,
                "service_response_mode": args.response_mode,
                "budgets": {
                    "per_variant": {"max_requests": BUDGET_REQUESTS, "max_seconds": BUDGET_SECONDS},
                    "shared": "character-change tests share one budget per passage",
                },
                "cohorts": {
                    "required": {
                        "eligible": len(manifest["eligibility"]["removal"]),
                        "attempted": len(cohorts["required"]),
                        "note": "Zero of 10 M1 word-swap outputs passed the blind review; the required removal rate is not applicable.",
                        "results": cohorts["required"],
                    },
                    "artificial": {
                        "description": "Short public-domain sentence watermarked with the key. Excluded from prose success rates.",
                        "initial_flagged": artificial["initial_flagged"],
                        "initial_green_fraction": artificial["green_fraction"],
                        "results": cohorts["artificial"],
                    },
                    "supplementary": {
                        "eligible": len(manifest["eligibility"]["supplementary_removal_rewrites"]),
                        "attempted": len(cohorts["supplementary"]),
                        "note": "Post-M1 sentence rewrites. The rewriting design was changed after the M1 evaluation, so this is reported separately from the required removal result.",
                        "results": cohorts["supplementary"],
                    },
                },
                "summary": summarize(cohorts),
            }
            (OUT / "report.json").write_text(
                json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            print(json.dumps(report["summary"], indent=1))
        finally:
            service.close()


if __name__ == "__main__":
    main()
