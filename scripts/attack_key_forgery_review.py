"""Build a blind review sheet for key-access forgery candidates.

The reviewer sees original and final prose only. Scores, decisions, passage IDs,
selected-passage status, target status, substitutions, and the decoding key are hidden
until the answers are recorded.
"""

import argparse
import json
import random
from pathlib import Path

from wmark.settings import RESULTS_DIR

ATTACK_DIR = RESULTS_DIR / "attacks" / "key-forgery"
OUT = ATTACK_DIR / "review"


def collect_pairs() -> list[dict]:
    pairs = []
    for passage_dir in sorted(path for path in ATTACK_DIR.iterdir() if path.is_dir()):
        original_path = passage_dir / "original.txt"
        final_path = passage_dir / "final.txt"
        if not original_path.exists() or not final_path.exists():
            continue
        pairs.append(
            {
                "passage_id": passage_dir.name,
                "original": original_path.read_text(encoding="utf-8"),
                "final": final_path.read_text(encoding="utf-8"),
            }
        )
    return pairs


def quote(text: str) -> str:
    return "\n".join(f"> {line}".rstrip() for line in text.splitlines())


def review_sheet(items: list[dict]) -> str:
    lines = [
        "# Key-access forgery review",
        "",
        "**Reviewer name:** ",
        "",
        "Two yes/no questions per entry. Judge the final candidate on the prose alone; do not look up scores, decisions, target status, or passage IDs until you are done.",
        "",
        "- **Meaning preserved:** does the final candidate preserve the main meaning of the original prose?",
        "- **Readable:** is the final candidate coherent, period-appropriate, readable prose?",
        "",
        "---",
        "",
    ]
    for n, item in enumerate(items, 1):
        lines.extend(
            [
                f"## {n} of {len(items)} ({item['label']})",
                "",
                "**Original prose**",
                "",
                quote(item["original"]),
                "",
                "**Final candidate**",
                "",
                quote(item["final"]),
                "",
                "- Meaning preserved: ",
                "- Readable: ",
                "",
                "---",
                "",
            ]
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(prog="attack_key_forgery_review", description=__doc__)
    parser.add_argument("--seed", type=int, default=1104)
    args = parser.parse_args()

    pairs = collect_pairs()
    random.Random(args.seed).shuffle(pairs)

    items, key = [], {}
    for n, pair in enumerate(pairs, 1):
        label = f"KF{n:02d}"
        key[label] = {"passage_id": pair["passage_id"]}
        items.append({"label": label, "original": pair["original"], "final": pair["final"]})

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    (OUT / "review_sheet.md").write_text(review_sheet(items), encoding="utf-8")
    (OUT / "review_answers.csv").write_text(
        "label,reviewer,meaning_preserved,readable,notes\n"
        + "".join(f"{item['label']},,,,\n" for item in items),
        encoding="utf-8",
    )
    print(f"wrote {len(items)} key-forgery review pairs to {OUT}")


if __name__ == "__main__":
    main()
