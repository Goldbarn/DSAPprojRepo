# Milestone 2 status

What is done, what is left, and where each piece lives. The assignment is section 5 of `project-description-2026-fall.md`.

| Part | Status | Where |
| --- | --- | --- |
| Service | Done | `src/wmark/service.py`, `scripts/service_server.py`, demo in `results/service/` |
| Frozen inputs | Done | `results/attacks/m2-inputs/`, check with `scripts/m2_freeze.py --check` |
| Removal with query access | Run; **review pending** | `results/attacks/removal/` |
| Key-access forgery | Done, reviewed | `results/attacks/key-forgery/` |
| Query-access forgery (A, B, C) | Run; **review pending** | `results/attacks/query-forgery/` |
| Report (max 6 pages) | Drafted, 4 pages | `report/MS2report.md` |
| Policy memo (max 2 pages) | Drafted, 2 pages | `report/MS2memo.md` |
| Contribution statement | Drafted | `README.md` |

## Detector results so far

| Attack | Eligible | Detector successes | After review |
| --- | ---: | ---: | --- |
| Removal, word substitution | 9 | 9 | pending |
| Removal, punctuation | 9 | 9 | pending (all 9 were unreadable in the earlier review) |
| Removal, letter case and invisible characters | 9 | 0 | none changed the text |
| Key forgery | 10 | 7 | 0 full successes (only one output was readable, and it was not flagged) |
| Query forgery, each of A, B, C | 5 | 5 | pending |

The required removal set (the Milestone 1 word swaps) has no eligible passages, so its rate is not applicable. The removal rows above use the post-Milestone 1 rewrites and are reported separately.

## Left to do

1. **Blind review.** Wil fills in `results/attacks/removal/review/review_sheet.md` (20 pairs) and `results/attacks/query-forgery/review/review_sheet.md` (15 pairs), then run:
   ```sh
   uv run python scripts/apply_reviews.py --reviewer "Wil Nahra"
   ```
2. **Report and memo.** Replace every "pending" and bracketed note in `report/MS2report.md` with the review results, and update the memo's evidence paragraph if needed. Team agrees on both.
3. **Contribution statement.** Each member checks their Milestone 2 row in `README.md` and adds report and memo credits.
4. **PDFs.** With Times New Roman installed, build and commit `report/MS2report.pdf` and `report/MS2memo.pdf`, and confirm the page limits.
5. **Submit.** Give course staff repository access, then submit the report, memo, and repository link.
