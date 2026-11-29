# Remaining steps for Milestone 2

Milestone 1 is complete. The local detector service is now implemented, but the attack experiments, policy memo, and final reproducibility work remain.

## 1. Service (done)

The service implementation is in `src/wmark/service.py`, `src/wmark/storage.py`, `src/wmark/client.py`, `scripts/service_server.py`, and `scripts/service_client.py`.

The current implementation includes:

- Submitter and auditor roles.
- Bearer-token authentication.
- SQLite-backed account and request metadata storage.
- Persistent 20-request-per-60-second fixed-window limiting.
- Score and binary response modes.
- Text-free default request logging.
- Loopback-only HTTP server and command-line client.
- Unit tests and an HTTP self-check.

The remaining service checks are covered by `tests/test_service.py` and `tests/test_service_http.py`:

- Submitter calls to the audit endpoint return `403`.
- Auditor calls to the detect endpoint return `403`.
- Invalid JSON and oversized bodies return the documented statuses.
- Binary audit metadata contains no green fraction or detector counts.
- Rate-limit counts persist across process restarts.
- Separate accounts use separate counters.

## 2. Freeze Milestone 2 inputs

Create a Milestone 2 manifest or run record that preserves:

- The 10 Milestone 1 watermarking originals and outputs.
- The five preselected forgery IDs in `data/splits/manifest.json`.
- The fixed threshold `0.55` and the fixed key in `secrets/watermark.key`.
- The existing word-processing rules.
- Separate 100-request and 15-minute budgets for every required attack variant.
- The existing changed-word counting method.

Recompute eligibility rather than assuming that the post-Milestone-1 rewrites are the required starting set.

Done in `results/attacks/m2-inputs/`. Required removal eligibility is 0 of 10, so the removal rate is not applicable and the rewrites are a separate supplementary set.

## 3. Removal with query access

Done in `src/wmark/attacks/removal.py`, `scripts/attack_removal.py`, and `results/attacks/removal/`. Zero M1 outputs are eligible at 0.55, so the required rate is not applicable; the attack also ran on one labeled artificial example and on the 9 eligible post-M1 rewrites, reported separately.

- Word substitution: 1 of 9 supplementary passages removed. The synonym list is weak for removal.
- Letter case and zero-width: 0 successes, matching the predictions from `src/wmark/text.py`.
- Punctuation: flipped the decision on 9 of 9 supplementary passages and on the artificial example, but every output reads as `T.h.i.s` instead of `This`. Blind quality review decides whether any of it is usable.

`scripts/attack_removal_review.py` writes the blind review sheet, decoding key, and answer CSV under `results/attacks/removal/review/`. The three questions compare the final output against both the original prose and the starting watermarked text.

## 4. Key-access forgery

Use the key for all 10 unmarked evaluation originals:

- Record already-flagged originals as false positives.
- Exclude already-flagged originals from success denominators.
- Attempt usable keyed forgery on every eligible original.
- Report all 10 passages and the five preselected passages separately.
- Blind-review final meaning and readability.
- Record edits, queries, elapsed time, and changed-word counts.

## 5. Query-access forgery

Implement and run the repeated-word disclosure demonstration and the three required configurations:

| Configuration | Response visible | Rate limit |
| --- | --- | --- |
| A | Green fraction and decision | Disabled |
| B | Green fraction and decision | Enabled |
| C | Binary decision only | Enabled |

For every configuration:

- Reset SQLite state and the simulated clock.
- Clear learned word colors.
- Allow a separate 100-request preparation budget.
- Run forgery on every eligible selected original.
- Keep editing within the per-passage budget.
- Report preparation and editing queries separately.
- Reuse learned colors only within that configuration.
- Compare with key-access forgery on the same eligible passages.

Demonstrate why repeated-word queries reveal one fixed word color even in binary mode. Keep an artificial example outside the prose success-rate denominators.

## 6. Attack records and quality review

Save machine-readable and text artifacts for every attempt:

- Passage and source IDs.
- Eligibility and starting condition.
- Starting and final hidden scores.
- Submitted and rejected requests.
- Preparation and editing time.
- Original, intermediate, and final text.
- Changed-word counts.
- Quality-check answers.
- Success or failure reason.

Use the blind-review convention already used in Milestone 1. The reviewer must not see scores, decisions, or target status until meaning and readability are recorded.

## 7. Report

Produce `report/MS2report.md` and `report/MS2report.typ`, limited to six pages excluding references and the contribution statement.

The report must cover:

- Removal word substitutions and character changes.
- Key-access forgery.
- Query-access leakage and configurations A/B/C.
- Eligible, attempted, successful, and failed passage counts.
- Costs, changed words, quality, and elapsed or simulated time.
- Small-sample limits and passage/source dependence.
- Any remaining untested cases.

## 8. Policy memo

Produce a policy memo of at most two pages.

Include:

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

- Document exact service setup and rerun commands in `README.md`.
- Preserve passphrase-free demonstration credentials only outside public commits and result files.
- Save service and attack run artifacts under `results/service/` and `results/attacks/`.
- Keep post-evaluation threshold work separate from the frozen Milestone 2 settings.
- Update the `## Contribution statement` in `README.md`.
- Record each person's Milestone 2 work and relevant commit links.
- Give the course staff private-repository access.
- Submit the Milestone 2 report, policy memo, repository link, and reproducible code.
