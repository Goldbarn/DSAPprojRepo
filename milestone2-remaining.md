# Remaining steps for Milestone 2

Milestone 1 is complete. Sections 1 to 6 are done on `main`. Sections 7 to 9 remain.

## Status

| Section | Status |
| --- | --- |
| 1. Service | done, PR #4 |
| 2. Freeze Milestone 2 inputs | done, PR #5 |
| 3. Removal with query access | done, PR #6 |
| 4. Key-access forgery | done, PR #9 |
| 5. Query-access forgery | done, PR #10 |
| 6. Attack records and quality review | done, all 40 pairs reviewed and merged |
| 7. Report | drafted, `report/MS2report.md` (4 pages with Liberation Serif) |
| 8. Policy memo | drafted, `report/MS2memo.md` (2 pages) |
| 9. Reproducibility and contribution | partial, all attack commands documented; contribution statement half done |

## 1. Service (done)

Implementation in `src/wmark/service.py`, `src/wmark/storage.py`, `src/wmark/client.py`, `scripts/service_server.py`, and `scripts/service_client.py`. Checks in `tests/test_service.py` and `tests/test_service_http.py` cover:

- Submitter calls to the audit endpoint return `403` and are logged.
- Auditor calls to the detect endpoint return `403` and are logged.
- Invalid JSON, invalid UTF-8, wrong-shaped bodies, and empty bodies return `400`.
- Bodies over 1,048,576 bytes return `413`; a body exactly at the limit is accepted.
- Binary audit metadata omits the green fraction and `word_count`.
- Rate-limit counters persist across process restarts.
- Separate accounts keep separate counters.

The detect status codes are documented in `README.md`.

## 2. Freeze Milestone 2 inputs (done)

Record in `results/attacks/m2-inputs/`, written by `scripts/m2_freeze.py` and verified by `scripts/m2_freeze.py --check`. It preserves:

- The 10 Milestone 1 watermarking originals and the Milestone 1 word-swap outputs, plus the post-Milestone 1 sentence rewrites as a separate labeled set.
- The five preselected forgery IDs from `data/splits/manifest.json`, with that file's SHA-256.
- The fixed threshold `0.55`, the SHA-256 of `config/settings.toml`, and the SHA-256 of `secrets/watermark.key` (the key itself is not stored).
- The word-processing rules, in writing and as the SHA-256 of `src/wmark/text.py`.
- Separate 100-request, 15-minute budgets for every attack variant, a shared budget for the three character-change tests, and a separate 100-request preparation budget for each query-forgery configuration.
- The changed-word counting method (`wmark.text.changed_words`).

Recomputed eligibility at 0.55:

| Attack | Eligible |
| --- | --- |
| Removal, M1 word-swap outputs | 0 of 10. Seven are flagged, but none passed blind review, so the rate is not applicable |
| Key forgery | 10 of 10 |
| Query forgery, the five preselected | 5 of 5 |
| Supplementary removal, post-M1 rewrites | 9 of 10 (`46-0155` is unflagged) |

## 3. Removal with query access (done)

Attack code in `src/wmark/attacks/removal.py`; driver in `scripts/attack_removal.py`; artifacts under `results/attacks/removal/`. The attack code uses only the service interface.

- Required set: 0 eligible, rate is not applicable.
- Artificial example: one labeled passage, watermarked by the driver, attacked and saved; excluded from prose success rates.
- Supplementary set, 9 post-M1 rewrites:
  - Word substitution: 1 success. Limited by the synonym list, which was built to add green words rather than find red replacements for green ones.
  - Letter case: 0 successes, matching the prediction (detector casefolds).
  - Zero-width and format characters: 0 successes, matching the prediction (Cf removed by `preprocess()`).
  - Punctuation: 9 successes at the detector, but every output reads as `T.h.i.s` instead of `This`.
  - Character-change combined: 9 of 9 at the detector.
- No request was rejected. Every submitted request, including rejects, is in `attempts.jsonl` next to the variant's `result.json`.

`scripts/attack_removal_review.py` writes the blind review sheet, decoding key, and answer CSV under `results/attacks/removal/review/`. The three yes/no questions compare the final output against both the original prose and the starting watermarked text. The 15 pairs where the attack kept at least one change were blind-reviewed; see section 6.

## 4. Key-access forgery (done)

Implementation in `src/wmark/attacks/key_forgery.py`, `scripts/attack_key_forgery.py`, and `scripts/attack_key_forgery_review.py`; artifacts under `results/attacks/key-forgery/`. Key access verifies candidates locally, so the run used 0 service requests.

| Set | Eligible | Detector successes | Meaning kept and readable | Full successes |
| --- | ---: | ---: | ---: | ---: |
| All 10 | 10 | 7 | 1 | 0 |
| Five preselected | 5 | 3 | 1 | 0 |

No original was already flagged. Every candidate kept the meaning; the only readable one (`1184-1511`) stayed unflagged at 0.544.

## 5. Query-access forgery (done)

Implementation in `src/wmark/attacks/query_forgery.py`, `scripts/attack_query_forgery.py`, and `scripts/attack_query_forgery_review.py`; artifacts under `results/attacks/query-forgery/`. The run repeated 1000-word probes to demonstrate fixed color disclosure, with a separate 100-request preparation budget and a 100-request/900-second budget per selected passage.

| Configuration | Response visible | Rate limit | Detector successes | Meaning kept and readable | Rejected requests |
| --- | --- | --- | ---: | ---: | ---: |
| A | Green fraction and decision | Disabled | 0/5 | 4/5 | 0 |
| B | Green fraction and decision | Enabled | 0/5 | 4/5 | 2 |
| C | Decision only | Enabled | 0/5 | 5/5 | 2 |

No query-forgery original was already flagged. Service state and learned colors reset independently for A, B, and C. Preparation and editing queries are separated in `preparation_attempts.jsonl` and each passage's `attempts.jsonl`. No configuration produced a full success.

## 6. Attack records and quality review (done)

Every attack writes per-attempt `attempts.jsonl`, per-passage `result.json`, original and final text, and a `report.json` summary. Will Nahra blind-reviewed all 40 pairs (15 removal, 10 key forgery, 15 query forgery) in the `review/review_sheet.md` files. `scripts/apply_reviews.py` copies those answers into `review_answers.csv` and merges `quality_success` and `overall_success` into every `result.json` and `report.json`.

Removal outcome after review: 1 full success (`1400-0614`, word substitution). All 10 punctuation outputs kept the meaning but were judged unreadable.

Full successes across Milestone 2: removal 1, key forgery 0, query forgery 0.

## 7. Report

Produce `report/MS2report.md` and `report/MS2report.typ`, limited to six pages excluding references and the contribution statement. Cover:

- Removal word substitutions and character changes.
- Key-access forgery.
- Query-access leakage and configurations A/B/C.
- Eligible, attempted, successful, and failed passage counts.
- Costs, changed words, quality, and elapsed or simulated time.
- Small-sample limits and passage/source dependence.
- Any remaining untested cases.

## 8. Policy memo

Produce a policy memo of at most two pages. Include:

- Deployment recommendation and explicitly refused uses.
- The 0.55 threshold and 3/150 Milestone 1 false-positive result.
- An assumed annual submission volume and false-flag estimate.
- Uncertainty, test-data similarity, and limits on public-domain evidence.
- Submitter and auditor access rules.
- Logging, retention, access, and appeal procedures.
- Required evidence for a cheating allegation.
- Key-disclosure response and reassessment of earlier detections.
- Assessment of per-account watermark keys, copying, forgery, multiple testing, and false matches.

## 9. Reproducibility and contribution

- Document exact service setup and rerun commands in `README.md` (done for the service, all three attacks, and the review merge).
- Preserve passphrase-free demonstration credentials only outside public commits and result files.
- Save service and attack run artifacts under `results/service/` and `results/attacks/` (done).
- Keep post-evaluation threshold work separate from the frozen Milestone 2 settings (already satisfied: Milestone 2 uses the 0.55 threshold from `config/settings.toml`, and the length-based thresholds live in `settings_v2.toml` and `settings_v3.toml`).
- Update the `## Contribution statement` in `README.md` with Milestone 2 work and commit links (Milestone 1 rows exist; Milestone 2 work still needs adding).
- Give the course staff private-repository access.
- Submit the Milestone 2 report, policy memo, repository link, and reproducible code.
