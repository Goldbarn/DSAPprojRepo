# Milestone 2 status

What is done, what is left, and where each piece lives. The assignment is section 5 of `project-description-2026-fall.md`.

| Part | Status | Where |
| --- | --- | --- |
| Service | Done | `src/wmark/service.py`, `scripts/service_server.py`, demo in `results/service/` |
| Frozen inputs | Done | `results/attacks/m2-inputs/`, check with `scripts/m2_freeze.py --check` |
| Removal with query access | Done, reviewed | `results/attacks/removal/` |
| Key-access forgery | Done, reviewed | `results/attacks/key-forgery/` |
| Query-access forgery (A, B, C) | Done, reviewed | `results/attacks/query-forgery/` |
| Report (max 6 pages) | Drafted, 5 pages | `report/MS2report.md` |
| Policy memo (max 2 pages) | Drafted, 2 pages | `report/MS2memo.md` |
| Contribution statement | Drafted | `README.md` |

## Detector results so far

| Attack | Eligible | Detector successes | After review |
| --- | ---: | ---: | --- |
| Removal, word substitution | 9 | 9 | 8 full successes (one unreadable) |
| Removal, punctuation | 9 | 9 | 0 (all unreadable) |
| Removal, letter case and invisible characters | 9 | 0 | none changed the text |
| Key forgery | 10 | 7 | 0 full successes (only one output was readable, and it was not flagged) |
| Query forgery, each of A, B, C | 5 | 2 | 0 (all unreadable) |

The required removal set (the Milestone 1 word swaps) has no eligible passages, so its rate is not applicable. The removal rows above use the post-Milestone 1 rewrites and are reported separately.

## Left to do

1. ~~**Blind review.**~~ Done (#17, applied in #18).
2. **Report and memo.** Review results are filled in. Team agrees on both.
3. **Contribution statement.** Each member checks their Milestone 2 row in `README.md` and adds report and memo credits.
4. **PDFs.** With Times New Roman installed, build and commit `report/MS2report.pdf` and `report/MS2memo.pdf`, and confirm the page limits.
5. **Submit.** Give course staff repository access, then submit the report, memo, and repository link.
