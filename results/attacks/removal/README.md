# Removal attack with query access

`scripts/attack_removal.py` writes this directory. The attack code (`src/wmark/attacks/removal.py`) only talks to the service. It never sees the key or word colors.

## What was attacked

| Cohort | Starting text | Attempted |
| --- | --- | --- |
| Required | Milestone 1 word-swap outputs | 0. None passed the Milestone 1 quality review, so the rate is **not applicable** |
| Artificial | One labeled passage the driver watermarked | 1, excluded from success rates |
| Supplementary | Post-Milestone 1 sentence rewrites | 9 of 10 (`46-0155` is not flagged at 0.55) |

## Variants

Each variant starts from a fresh copy of the watermarked text. Word substitution has its own 100-request, 15-minute budget per passage. The three character-change tests share one budget.

| Variant | What it does | Prediction from `src/wmark/text.py` |
| --- | --- | --- |
| `word_substitution` | Tries synonyms from `data/synonyms_keyless.json` (written without the key, sharing no swap with the keyed list) and keeps a swap when the score drops | Should work: the rewrites sit only 0.013 to 0.036 above the threshold |
| `letter_case` | Lower, upper, and alternating case | No effect: words are casefolded |
| `punctuation` | Puts `.`, `_`, or `!` inside and around words | Splits words into letters, so the score can move either way |
| `zero_width_format` | Puts zero-width and other invisible characters inside words | No effect: these characters are removed before counting |

## Results at threshold 0.55 (supplementary cohort)

| Variant | Attempted | Unflagged | Requests (total) | Rejected |
| --- | ---: | ---: | ---: | ---: |
| `word_substitution` | 9 | 9 | 83 | 0 |
| `letter_case` | 9 | 0 | 36 | 0 |
| `punctuation` | 9 | 9 | 18 | 0 |
| `zero_width_format` | 9 | 0 | 36 | 0 |
| Character changes combined | 9 | 9 | 90 | 0 |

The artificial example was unflagged by word substitution (6 requests) and by punctuation (2 requests).

Word substitution changed 2 to 8 words per passage, using 4 to 14 requests. Every punctuation output reads as `T.h.i.s` instead of `This`. A removal counts as a full success only if the blind review in `review/` marks it as keeping its meaning and readable. Wil Nahra reviewed every changed output:

| Variant | Unflagged | Kept meaning (both texts) | Readable | Full successes |
| --- | ---: | ---: | ---: | ---: |
| `word_substitution` | 9 | 9 | 8 | **8 of 9** |
| `punctuation` | 9 | 9 | 0 | 0 of 9 |
| Character changes combined | 9 | 9 | 0 | 0 of 9 |

The one word-substitution output judged unreadable was `2554-0062`. The artificial example's word-substitution and punctuation outputs were both judged unreadable.

## Files per passage

```
<cohort>/<passage-id>/
  original_prose.txt          unchanged source
  starting_watermarked.txt    the text every variant starts from
  <variant>/
    final.txt                 the attacked text
    result.json               decision, requests, time, stop reason, review outcome
    attempts.jsonl            every request sent, including rejected ones
```
