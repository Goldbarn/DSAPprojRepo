"""Frozen Milestone 2 inputs: build the run record, recompute eligibility, and verify nothing has drifted.

Driver-side only. This module loads the key to recompute hidden scores, so attack code must not import it.
"""

import hashlib
import json
from pathlib import Path

from wmark.color import load_key
from wmark.detector import detect
from wmark.records import read_csv, read_jsonl
from wmark.settings import KEY_PATH, RESULTS_DIR, ROOT, SETTINGS_PATH, SPLITS_DIR, load_settings

OUT_DIR = RESULTS_DIR / "attacks" / "m2-inputs"
MANIFEST_PATH = OUT_DIR / "manifest.json"
M1_RUN = RESULTS_DIR / "evaluation" / "run-20261031-124055"
REWRITES = RESULTS_DIR / "rewrite" / "evaluation" / "watermarked"
REVIEW_ANSWERS = RESULTS_DIR / "human-review" / "review_answers.csv"
REVIEW_KEY = RESULTS_DIR / "human-review" / "key.json"
TEXT_RULES = ROOT / "src" / "wmark" / "text.py"
THRESHOLD = 0.55
MAX_REQUESTS = 100
MAX_SECONDS = 900

# Each entry gets its own 100-request, 15-minute budget per passage. The three character-change tests share one.
ATTACK_VARIANTS = (
    "removal_word_substitution",
    "removal_character_changes",
    "key_forgery",
    "query_forgery_A",
    "query_forgery_B",
    "query_forgery_C",
)
PREPARATION_VARIANTS = ("query_forgery_A", "query_forgery_B", "query_forgery_C")

WORD_RULES = [
    "NFKC normalization",
    "Apostrophes U+2019 U+2018 U+02BC U+FF07 become U+0027",
    "Unicode category Cf removed before tokenizing",
    "Words are runs of letters, optionally joined by internal apostrophes; digits, punctuation, hyphens, "
    "and whitespace separate words",
    "Casefolded",
    "Input with no words is rejected; a score equal to the threshold is unflagged (exact rational comparison)",
]
CHANGED_WORDS_METHOD = (
    "wmark.text.changed_words: difflib.SequenceMatcher over normalized word sequences; each replace, insert, "
    "or delete block counts as the larger of its two sides"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def review_answers() -> dict[tuple[str, str], dict]:
    """Official blind review answers keyed by (method, passage id)."""
    labels = json.loads(REVIEW_KEY.read_text(encoding="utf-8"))
    answers = {}
    for row in read_csv(REVIEW_ANSWERS):
        entry = labels[row["label"]]
        answers[(entry["method"], entry["id"])] = {
            "label": row["label"],
            "reviewer": row["reviewer"],
            "meaning_preserved": row["meaning_preserved"],
            "readable": row["readable"],
            "usable": row["meaning_preserved"] == "yes" and row["readable"] == "yes",
        }
    return answers


def score(text: str, key: bytes) -> dict:
    result = detect(text, key, THRESHOLD)
    return {
        "green": result.green,
        "total": result.total,
        "distinct": result.distinct,
        "green_fraction": round(result.green_fraction, 6),
        "flagged": result.flagged,
    }


def output_record(method: str, path: Path, passage_id: str, key: bytes, answers: dict) -> dict:
    text = path.read_text(encoding="utf-8")
    scored = score(text, key)
    review = answers[(method, passage_id)]
    return {
        "path": rel(path),
        "sha256": sha256_bytes(text.encode("utf-8")),
        "score": scored,
        "review": review,
        "removal_eligible": scored["flagged"] and review["usable"],
    }


def build_manifest() -> tuple[dict, list[dict]]:
    settings = load_settings()
    if settings.threshold != THRESHOLD or not settings.frozen:
        raise ValueError(f"{rel(SETTINGS_PATH)} must be frozen at threshold {THRESHOLD}")
    key = load_key(KEY_PATH)
    split_manifest_path = SPLITS_DIR / "manifest.json"
    forgery_ids = json.loads(split_manifest_path.read_text(encoding="utf-8"))["forgery"]["ids"]
    answers = review_answers()

    passages, copies = [], []
    for p in read_jsonl(SPLITS_DIR / "evaluation_wm.jsonl"):
        original_score = score(p["text"], key)
        primary = output_record("word_swaps", M1_RUN / "watermarked" / f"{p['id']}.txt", p["id"], key, answers)
        rewrite = output_record("rewriting", REWRITES / f"{p['id']}.txt", p["id"], key, answers)
        passages.append(
            {
                "id": p["id"],
                "source_id": p["source_id"],
                "forgery_selected": p["id"] in forgery_ids,
                "original": {
                    "sha256": sha256_bytes(p["text"].encode("utf-8")),
                    "score": original_score,
                    "false_positive": original_score["flagged"],
                },
                "m1_output": primary,
                "post_m1_rewrite": rewrite,
            }
        )
        copies.append(
            {
                "id": p["id"],
                "source_id": p["source_id"],
                "original": p["text"],
                "m1_output": (M1_RUN / "watermarked" / f"{p['id']}.txt").read_text(encoding="utf-8"),
                "post_m1_rewrite": (REWRITES / f"{p['id']}.txt").read_text(encoding="utf-8"),
            }
        )

    def ids(condition: str) -> list[str]:
        return [p["id"] for p in passages if eval_condition(p, condition)]

    manifest = {
        "milestone": 2,
        "threshold": THRESHOLD,
        "settings": {"path": rel(SETTINGS_PATH), "sha256": sha256_file(SETTINGS_PATH)},
        "key": {"path": rel(KEY_PATH), "sha256": sha256_file(KEY_PATH)},
        "word_processing": {"rules": WORD_RULES, "path": rel(TEXT_RULES), "sha256": sha256_file(TEXT_RULES)},
        "changed_words_method": CHANGED_WORDS_METHOD,
        "budgets": {
            "per_passage": {v: {"max_requests": MAX_REQUESTS, "max_seconds": MAX_SECONDS} for v in ATTACK_VARIANTS},
            "preparation": {v: {"max_requests": MAX_REQUESTS} for v in PREPARATION_VARIANTS},
            "shared": {"removal_character_changes": ["letter_case", "punctuation", "zero_width_format"]},
        },
        "forgery_selection": {
            "ids": forgery_ids,
            "path": rel(split_manifest_path),
            "sha256": sha256_file(split_manifest_path),
        },
        "sources": {
            "originals": {"path": rel(SPLITS_DIR / "evaluation_wm.jsonl")},
            "m1_outputs": {"path": rel(M1_RUN / "watermarked"), "method": "word_swaps"},
            "post_m1_rewrites": {"path": rel(REWRITES), "method": "rewriting", "note": "post-evaluation design"},
            "review": {"answers": rel(REVIEW_ANSWERS), "key": rel(REVIEW_KEY)},
        },
        "eligibility": {
            "removal": ids("removal"),
            "key_forgery": ids("key_forgery"),
            "query_forgery": ids("query_forgery"),
            "supplementary_removal_rewrites": ids("supplementary_removal"),
        },
        "passages": passages,
    }
    return manifest, copies


def eval_condition(p: dict, condition: str) -> bool:
    unflagged_original = not p["original"]["false_positive"]
    if condition == "removal":
        return p["m1_output"]["removal_eligible"]
    if condition == "key_forgery":
        return unflagged_original
    if condition == "query_forgery":
        return unflagged_original and p["forgery_selected"]
    if condition == "supplementary_removal":
        return p["post_m1_rewrite"]["removal_eligible"]
    raise ValueError(condition)


def write_manifest() -> dict:
    manifest, copies = build_manifest()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    with (OUT_DIR / "passages.jsonl").open("w", encoding="utf-8") as f:
        for row in copies:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return manifest


def verify_manifest(path: Path = MANIFEST_PATH) -> list[str]:
    """Differences between the saved manifest and the inputs on disk. Empty means the inputs are unchanged."""
    saved = json.loads(path.read_text(encoding="utf-8"))
    current, copies = build_manifest()
    problems = [f"{field} changed" for field in current if saved.get(field) != current[field]]
    saved_copies = read_jsonl(path.parent / "passages.jsonl")
    if saved_copies != copies:
        problems.append("passages.jsonl differs from the source texts")
    return problems
