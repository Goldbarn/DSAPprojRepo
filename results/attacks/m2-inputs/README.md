# Frozen Milestone 2 inputs

Written once by `scripts/m2_freeze.py`, checked with `scripts/m2_freeze.py --check`.

- `manifest.json`: threshold 0.55, SHA-256 fingerprints of `config/settings.toml`, `secrets/watermark.key`, and `src/wmark/text.py`, the word-processing rules, the changed-word counting method, per-variant budgets (100 requests and 15 minutes per passage, one shared budget for the three character-change tests, and a separate 100-request preparation budget for each query-forgery configuration), the five preselected forgery IDs, and the hidden scores and review answers behind each eligibility decision.
- `passages.jsonl`: copies of the 10 Milestone 1 watermarking originals, their Milestone 1 word-swap outputs, and the post-Milestone 1 sentence rewrites.

The manifest holds hidden scores, so only the experiment driver may read it. Attack code does not.

## Recomputed eligibility at 0.55

| Attack | Starting text | Eligible |
| --- | --- | --- |
| Removal | Milestone 1 word-swap outputs | 0 of 10. Seven are flagged, but none passed the blind review, so the rate is not applicable |
| Key forgery | Unmarked originals | 10 of 10 |
| Query forgery | The five preselected originals | 5 of 5 |
| Removal, supplementary | Post-Milestone 1 sentence rewrites | 9 of 10. `46-0155` scores 0.537 and is unflagged |

The supplementary removal set uses a design changed after the Milestone 1 evaluation, so it is reported separately from the required removal result. At the fixed 0.55 threshold, `1184-1511` is flagged, although it was unflagged under the post-evaluation length-based thresholds.
