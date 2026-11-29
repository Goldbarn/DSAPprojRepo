# Remaining steps for Milestone 2

Milestone 1 is complete. Sections 1 to 3 are done on `main`. Sections 4 to 9 still remain.

## Status

| Section | Status |
| --- | --- |
| 1. Service | done, PR #4 |
| 2. Freeze Milestone 2 inputs | done, PR #5 |
| 3. Removal with query access | done, PR #6 |
| 4. Key-access forgery | done, PR #7 |
| 5. Query-access forgery | done; blind review pending |
| 6. Attack records and quality review | partial, removal pairs await human review |
| 7. Report | not started |
| 8. Policy memo | not started |
| 9. Reproducibility and contribution | partial, attack commands and layout documented; contribution statement not yet updated |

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

`scripts/attack_removal_review.py` writes the blind review sheet, decoding key, and answer CSV under `results/attacks/removal/review/`. The three yes/no questions compare the final output against both the original prose and the starting watermarked text. The 15 pairs where the attack kept at least one change still need a human reviewer.

## 4. Key-access forgery

Use the key for all 10 unmarked evaluation originals:

- Record already-flagged originals as false positives.
- Exclude already-flagged originals from success denominators.
- Attempt usable keyed forgery on every eligible original.
- Report all 10 passages and the five preselected passages separately.
- Blind-review final meaning and readability.
- Record edits, queries, elapsed time, and changed-word counts.

The frozen inputs already hold the per-passage score and false-positive flag (none of the 10 originals are flagged at 0.55, so all 10 are eligible). Reuse the Milestone 1 watermarking pipeline for the edits; keep a separate run directory under `results/attacks/key-forgery/`.

## 5. Query-access forgery (done; blind review pending)

Implementation:

- `src/wmark/attacks/query_forgery.py`
- `scripts/attack_query_forgery.py`
- `scripts/attack_query_forgery_review.py`
- `results/attacks/query-forgery/`

The run repeated 1000-word probes to demonstrate fixed color disclosure, with a separate 100-request preparation budget and a 100-request/900-second budget per selected passage.

| Configuration | Response visible | Rate limit | Detector successes | Rejected requests |
| --- | --- | --- | ---: | ---: |
| A | Green fraction and decision | Disabled | 0/5 | 0 |
| B | Green fraction and decision | Enabled | 0/5 | 2 |
| C | Decision only | Enabled | 0/5 | 2 |

No query-forgery original was already flagged. Service state and learned colors reset independently for A, B, and C. Preparation and editing queries are separated in `preparation_attempts.jsonl` and each passage's `attempts.jsonl`.

The blind-review sheet is at `results/attacks/query-forgery/review/review_sheet.md`. It contains 15 pairs for the three configurations. Enter answers in `review_answers.csv`; keep `key.json` separate until review is complete.

## 6. Attack records and quality review

Save machine-readable and text artifacts for every attempt. The removal attack already does this (see `results/attacks/removal/<cohort>/<passage>/<variant>/`). Repeat for key-access and query-access forgery:

- Passage and source IDs.
- Eligibility and starting condition.
- Starting and final hidden scores (driver only).
- Submitted and rejected requests.
- Preparation and editing time.
- Original, intermediate, and final text.
- Changed-word counts.
- Quality-check answers.
- Success or failure reason.

The reviewer must not see scores, decisions, or target status until meaning and readability are recorded. The removal review sheet already follows this pattern; mirror it for the forgery outputs.

Outstanding review work:

- The 15 removal pairs in `results/attacks/removal/review/review_sheet.md`.
- All key-access and query-access forgery outputs, once they exist.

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

- Document exact service setup and rerun commands in `README.md` (done for the service and the removal attack; add key-access and query-access forgery commands when they exist).
- Preserve passphrase-free demonstration credentials only outside public commits and result files.
- Save service and attack run artifacts under `results/service/` and `results/attacks/` (removal artifacts are in `results/attacks/removal/`).
- Keep post-evaluation threshold work separate from the frozen Milestone 2 settings (already satisfied: Milestone 2 uses the 0.55 threshold from `config/settings.toml`, and the length-based thresholds live in `settings_v2.toml` and `settings_v3.toml`).
- Update the `## Contribution statement` in `README.md` with Milestone 2 work and commit links.
- Give the course staff private-repository access.
- Submit the Milestone 2 report, policy memo, repository link, and reproducible code.
