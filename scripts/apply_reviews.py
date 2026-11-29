"""Apply the blind review answers to the Milestone 2 attack records.

Reads the answers typed into each `review/review_sheet.md`, writes them to `review_answers.csv`,
decodes the labels with `key.json`, and merges quality and overall success into every
`result.json` and `report.json`. Rerun it after rerunning an attack driver, since the drivers
reset quality fields to pending. A sheet with no answers yet is skipped.
"""

import argparse
import csv
import json
import re
from pathlib import Path

from wmark.settings import RESULTS_DIR

ATTACKS = RESULTS_DIR / "attacks"
FIELDS = {
    "removal": ("meaning_vs_original", "meaning_vs_watermarked", "readable"),
    "key-forgery": ("meaning_preserved", "readable"),
    "query-forgery": ("meaning_preserved", "readable"),
}


def parse_sheet(path: Path, fields: tuple[str, ...]) -> dict[str, dict[str, bool]]:
    answers: dict[str, dict[str, bool]] = {}
    blank = 0
    for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]:
        label = re.match(r"\d+ of \d+ \((\w+)\)", block)
        if not label:
            continue
        values = re.findall(r"^- (?:Meaning[^:]*|Readable):[ \t]*(\S*)", block, flags=re.MULTILINE)
        if not any(values):
            blank += 1
            continue
        if len(values) != len(fields) or any(v.lower() not in ("yes", "no") for v in values):
            raise SystemExit(f"{path}: {label.group(1)} has missing or non yes/no answers: {values}")
        answers[label.group(1)] = {f: v.lower() == "yes" for f, v in zip(fields, values)}
    if answers and blank:
        raise SystemExit(f"{path}: {blank} entries are still blank")
    return answers


def write_csv(path: Path, answers: dict[str, dict[str, bool]], fields: tuple[str, ...], reviewer: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["label", "reviewer", *fields, "notes"])
        for label, row in answers.items():
            writer.writerow([label, reviewer, *("yes" if row[k] else "no" for k in fields), ""])


def quality(row: dict[str, bool]) -> bool:
    return all(row.values())


def merge(record: dict, row: dict[str, bool], detector_success: bool, reviewer: str) -> None:
    record["review"] = {"reviewer": reviewer, **row}
    record["quality_success"] = quality(row)
    record["overall_success"] = detector_success and quality(row)


def unreviewed(record: dict) -> None:
    record["quality_success"] = None
    record["overall_success"] = False
    record["review"] = "not reviewed: the attack kept no change"


def dump(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def apply_removal(answers: dict, key: dict, reviewer: str) -> dict:
    root = ATTACKS / "removal"
    by_target = {(v["cohort"], v["passage_id"], v["variant"]): answers[label] for label, v in key.items()}
    report = json.loads((root / "report.json").read_text(encoding="utf-8"))
    counts: dict[str, dict[str, dict[str, int]]] = {}
    for cohort, data in report["cohorts"].items():
        for passage in data["results"]:
            for variant, record in passage["variants"].items():
                row = by_target.get((cohort, passage["passage_id"], variant))
                if row is None:
                    unreviewed(record)
                else:
                    merge(record, row, record["success"], reviewer)
                dump(root / cohort / passage["passage_id"] / variant / "result.json", record)
                c = counts.setdefault(cohort, {}).setdefault(variant, {"reviewed": 0, "quality": 0, "overall": 0})
                c["reviewed"] += row is not None
                c["quality"] += record["quality_success"] is True
                c["overall"] += record["overall_success"]
    for cohort, variants in counts.items():
        for variant, c in variants.items():
            summary = report["summary"][cohort][variant]
            summary["reviewed"] = c["reviewed"]
            summary["quality_successes"] = c["quality"]
            summary["overall_successes"] = c["overall"]
    report["quality_review"] = {"status": "complete", "reviewer": reviewer}
    dump(root / "report.json", report)
    return report["summary"]


def summarize_forgery(results: list[dict]) -> dict[str, int]:
    return {
        "quality_successes": sum(r["quality_success"] is True for r in results),
        "overall_successes": sum(r["overall_success"] for r in results),
    }


def apply_key_forgery(answers: dict, key: dict, reviewer: str) -> dict:
    root = ATTACKS / "key-forgery"
    by_passage = {v["passage_id"]: answers[label] for label, v in key.items()}
    report = json.loads((root / "report.json").read_text(encoding="utf-8"))
    for record in report["results"]:
        merge(record, by_passage[record["passage_id"]], record["detector_success"], reviewer)
        record["success_reason"] = record["success_reason"].replace("_quality_review_pending", "")
        dump(root / record["passage_id"] / "result.json", record)
    groups = {
        "all_eligible": report["results"],
        "selected_for_query_forgery": [r for r in report["results"] if r["selected_for_query_forgery"]],
    }
    for name, results in groups.items():
        report["summary"][name].pop("usable_successes_pending_quality_review", None)
        report["summary"][name].update(summarize_forgery(results))
    report["quality_review"] = {"status": "complete", "reviewer": reviewer}
    dump(root / "report.json", report)
    return report["summary"]


def apply_query_forgery(answers: dict, key: dict, reviewer: str) -> dict:
    root = ATTACKS / "query-forgery"
    by_target = {(v["configuration"], v["passage_id"]): answers[label] for label, v in key.items()}
    report = json.loads((root / "report.json").read_text(encoding="utf-8"))
    for name, config in report["configurations"].items():
        for record in config["results"]:
            merge(record, by_target[(name, record["passage_id"])], record["detector_success"], reviewer)
            dump(root / name / record["passage_id"] / "result.json", record)
        config["summary"]["quality_review"] = "complete"
        config["summary"].update(summarize_forgery(config["results"]))
    comparison = report["key_access_comparison"]["selected_five"]
    comparison.pop("usable_successes_pending_quality_review", None)
    key_report = json.loads((ATTACKS / "key-forgery" / "report.json").read_text(encoding="utf-8"))
    comparison.update(
        {k: key_report["summary"]["selected_for_query_forgery"][k] for k in ("quality_successes", "overall_successes")}
    )
    report["quality_review"] = {"status": "complete", "reviewer": reviewer}
    dump(root / "report.json", report)
    return {name: config["summary"] for name, config in report["configurations"].items()}


def main() -> None:
    parser = argparse.ArgumentParser(prog="apply_reviews", description=__doc__)
    parser.add_argument("--reviewer", required=True)
    args = parser.parse_args()

    appliers = {"removal": apply_removal, "key-forgery": apply_key_forgery, "query-forgery": apply_query_forgery}
    for attack, fields in FIELDS.items():
        review = ATTACKS / attack / "review"
        answers = parse_sheet(review / "review_sheet.md", fields)
        if not answers:
            print(f"{attack}: review sheet not filled in yet, skipped")
            continue
        key = json.loads((review / "key.json").read_text(encoding="utf-8"))
        if set(answers) != set(key):
            raise SystemExit(f"{attack}: sheet labels do not match key.json")
        write_csv(review / "review_answers.csv", answers, fields, args.reviewer)
        print(attack, json.dumps(appliers[attack](answers, key, args.reviewer), indent=1))


if __name__ == "__main__":
    main()
