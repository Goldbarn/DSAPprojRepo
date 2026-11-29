# Key-access forgery

This run uses the frozen 32-byte key and the existing `wmark.watermark.watermark()` pipeline. No detector service requests are needed for key access; all verification is local. The request count is therefore 0, and the 100-request budget is not consumed.

A candidate is fully successful only if it is flagged and one blinded teammate judges both meaning preserved and readable as yes. Will Nahra blind-reviewed all 10 final candidates (`review/`), and `scripts/apply_reviews.py` merged the answers into each `result.json` and `report.json`.

Run `uv run python scripts/attack_key_forgery_review.py` to create the blind review sheet.

## Results

| Set | Eligible | Detector successes | Meaning kept and readable | Full successes |
| --- | ---: | ---: | ---: | ---: |
| All 10 | 10 | 7 | 1 | 0 |
| Five preselected | 5 | 3 | 1 | 0 |

All 10 candidates kept the meaning. Only `1184-1511` was judged readable, and it stayed unflagged at 0.544, so no keyed forgery was a full success.
