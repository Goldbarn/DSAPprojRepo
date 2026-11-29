"""Build a blind review sheet for removal attack outputs.

Each item shows the original prose, the starting watermarked text, and the final attack output.
The reviewer answers three yes/no questions per item without seeing the variant, passage ID,
decision, or cohort. The decoding key is written to `key.json` for the driver only.
"""

import argparse
import json
import random
from pathlib import Path

from wmark.settings import RESULTS_DIR

ATTACK_DIR = RESULTS_DIR / "attacks" / "removal"
OUT = ATTACK_DIR / "review"
VARIANTS = ("word_substitution", "letter_case", "punctuation", "zero_width_format")


def collect_pairs() -> list[dict]:
    pairs: list[dict] = []
    for cohort in ("required", "artificial", "supplementary"):
        cohort_dir = ATTACK_DIR / cohort
        if not cohort_dir.exists():
            continue
        for passage_dir in sorted(p for p in cohort_dir.iterdir() if p.is_dir()):
            original = (passage_dir / "original_prose.txt").read_text(encoding="utf-8")
            starting = (passage_dir / "starting_watermarked.txt").read_text(encoding="utf-8")
            for variant in VARIANTS:
                final_path = passage_dir / variant / "final.txt"
                if not final_path.exists():
                    continue
                final = final_path.read_text(encoding="utf-8")
                if final == starting:
                    continue  # nothing was accepted; nothing to review
                pairs.append(
                    {
                        "cohort": cohort,
                        "passage_id": passage_dir.name,
                        "variant": variant,
                        "original": original,
                        "starting": starting,
                        "final": final,
                    }
                )
    return pairs


def quote(text: str) -> str:
    return "\n".join(f"> {line}".rstrip() for line in text.splitlines())


def review_sheet(items: list[dict]) -> str:
    lines = [
        "# Removal attack review",
        "",
        "**Reviewer name:** ",
        "",
        "Three yes/no questions per entry. Judge on the prose alone; do not look up scores or decisions until you are done.",
        "",
        "- **Meaning vs original:** does the final preserve the main meaning of the ORIGINAL PROSE?",
        "- **Meaning vs watermarked:** does the final preserve the main meaning of the STARTING WATERMARKED text?",
        "- **Readable:** is the final readable prose, allowing for the period style?",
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
                "**Starting watermarked text**",
                "",
                quote(item["starting"]),
                "",
                "**Final attack output**",
                "",
                quote(item["final"]),
                "",
                "- Meaning vs original: ",
                "- Meaning vs watermarked: ",
                "- Readable: ",
                "",
                "---",
                "",
            ]
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(prog="attack_removal_review", description=__doc__)
    parser.add_argument("--seed", type=int, default=1103)
    args = parser.parse_args()

    pairs = collect_pairs()
    random.Random(args.seed).shuffle(pairs)

    items, key = [], {}
    for n, pair in enumerate(pairs, 1):
        label = f"RM{n:02d}"
        key[label] = {k: pair[k] for k in ("cohort", "passage_id", "variant")}
        items.append(
            {"label": label, "original": pair["original"], "starting": pair["starting"], "final": pair["final"]}
        )

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    (OUT / "review_sheet.md").write_text(review_sheet(items), encoding="utf-8")
    (OUT / "review_answers.csv").write_text(
        "label,reviewer,meaning_vs_original,meaning_vs_watermarked,readable,notes\n"
        + "".join(f"{item['label']},,,,,\n" for item in items),
        encoding="utf-8",
    )
    print(f"wrote {len(items)} review pairs to {OUT}")


if __name__ == "__main__":
    main()
