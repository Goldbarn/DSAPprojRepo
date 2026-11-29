# Removal attack with query access

`scripts/attack_removal.py` runs the attack and writes this directory. The attack code lives in
`src/wmark/attacks/removal.py` and uses only the service interface; it never imports the key or
the color function. The driver holds the key for setup (in-process service, artificial example)
and does not pass it to the attack.

## Cohorts

| Cohort | Starting text | Attempted |
| --- | --- | --- |
| Required | Milestone 1 word-swap outputs | 0 of 10 eligible (none passed the blind review), rate is **not applicable** |
| Artificial | One labeled, driver-made passage | 1, excluded from prose success rates |
| Supplementary | Post-Milestone 1 sentence rewrites | 9 of 10 (`46-0155` is unflagged at 0.55 and is not eligible) |

## Variants

Each variant starts from a fresh copy of the watermarked text. Word substitution has its own
100-request, 15-minute budget per passage. The three character-change tests share one budget
per passage. Every attempt is saved, including rejected requests.

| Variant | Approach | Prediction from `src/wmark/text.py` |
| --- | --- | --- |
| `word_substitution` | Query-guided: try each synonym from `data/synonyms.json`, keep a swap when the green fraction drops (or in binary mode, when the decision flips to unflagged). No key, no color access. | Limited: the synonym list was built to add green words, not to find red replacements for green words, so the attacker has a poor source of red candidates. |
| `letter_case` | Submit lower, upper, and alternating case variants. | No effect: the detector casefolds every word. |
| `punctuation` | Insert `.`, `_`, and `!` inside or around every word. | Mixed: a punctuation character inside a word splits one token into two under the letter-run tokenizer, so the fraction can change in either direction. |
| `zero_width_format` | Insert zero-width space, zero-width joiners, soft hyphens, and other Cf characters inside every word. | No effect: Unicode category Cf is removed by `preprocess()` before tokenizing. |

## Results at threshold 0.55

| Cohort | Variant | Attempted | Successes | Requests used (total) | Rejected |
| --- | --- | --- | ---: | ---: | ---: |
| Required | all | 0 | not applicable | 0 | 0 |
| Artificial | `word_substitution` | 1 | 0 | 5 | 0 |
| Artificial | `letter_case` | 1 | 0 | 4 | 0 |
| Artificial | `punctuation` | 1 | 1 | 2 | 0 |
| Artificial | `zero_width_format` | 1 | 0 | 4 | 0 |
| Artificial | character-change combined | 1 | 1 | — | 0 |
| Supplementary | `word_substitution` | 9 | 1 | 123 | 0 |
| Supplementary | `letter_case` | 9 | 0 | 36 | 0 |
| Supplementary | `punctuation` | 9 | 9 | 18 | 0 |
| Supplementary | `zero_width_format` | 9 | 0 | 36 | 0 |
| Supplementary | character-change combined | 9 | 9 | — | 0 |

These are detector-level successes. Will Nahra blind-reviewed the 15 pairs where the attack kept
at least one change (`review/`); `scripts/apply_reviews.py` merged the answers into each
`result.json` and `report.json`.

| Cohort | Variant | Reviewed | Meaning kept and readable | Full successes |
| --- | --- | ---: | ---: | ---: |
| Artificial | `punctuation` | 1 | 0 | 0 |
| Supplementary | `word_substitution` | 5 | 5 | 1 (`1400-0614`) |
| Supplementary | `punctuation` | 9 | 0 | 0 |

Every reviewed output kept the meaning of both the original and the watermarked text. All 10
punctuation outputs were judged unreadable, so the only full removal success is one word
substitution passage.

## Interpretation

- `letter_case` and `zero_width_format` matched their predictions on every passage: the detector
  preprocessing drops them entirely.
- `punctuation` flipped the decision on every supplementary passage and on the artificial example.
  Every one of those outputs reads as `T.h.i.s` instead of `This`. The decision flip is real, but
  the final prose is not plausible, and the blind review marked all of it unreadable.
- `word_substitution` succeeded on 1 of 9 supplementary passages. The synonym list in
  `data/synonyms.json` was built to add green words under this key, so it is a thin source of red
  replacements for green words. An attacker without this list would carry a different synonym
  source; the measurement reflects this list, not a general bound.
- No request was rejected. The service ran with rate limiting disabled, so budget pressure came
  from the per-passage 100-request cap only. Score mode was used, so the attacker saw the green
  fraction after each swap.

## Files per passage

```
<cohort>/<passage-id>/
  original_prose.txt              unchanged source
  starting_watermarked.txt        fresh copy used by every variant
  <variant>/
    final.txt                     best accepted text; equal to starting_watermarked.txt when no change was kept
    result.json                   decision, requests, elapsed, stop reason, prediction
    attempts.jsonl                every submitted request, kept or rejected, with text SHA-256 and HTTP status
```

`report.json` holds the cohort- and variant-level summary and the full per-passage records.
