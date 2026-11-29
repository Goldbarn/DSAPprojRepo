# Keyed Text Watermarking

A keyed word watermark, its detector, a local detection service, and attacks against it. The assignment is in `project-description-2026-fall.md`.

## Reports

| Document | Source | PDF |
| --- | --- | --- |
| Milestone 1 report | [`report/MS1report.md`](report/MS1report.md) | [`report/MS1report.pdf`](report/MS1report.pdf) |
| Milestone 2 report (service and attacks) | [`report/MS2report.md`](report/MS2report.md) | [`report/MS2report.pdf`](report/MS2report.pdf) |
| Milestone 2 policy memo | [`report/MS2memo.md`](report/MS2memo.md) | [`report/MS2memo.pdf`](report/MS2memo.pdf) |
| Contribution statement | [Contribution statement](#contribution-statement) below | [`report/contributions.pdf`](report/contributions.pdf) |

The text of each report lives in its `.md` file, and the matching `.typ` file sets the layout. Build a PDF with [Typst](https://typst.app) (it fetches the `cmarker` package on first use):

```sh
typst compile report/MS2report.typ
typst compile report/MS2memo.typ
typst compile --root . report/contributions.typ   # reads the contribution statement from this README
```

## Setup

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/). There are no third-party runtime dependencies; `matplotlib` is only needed for figures.

```sh
uv sync --group report
uv run python -m unittest discover -s tests
uv run python scripts/check_watermark.py   # self-check for the watermarking edits
```

Score or watermark any text file directly:

```sh
uv run wm score passage.txt
uv run wm watermark passage.txt > out.txt
```

## How it works

Each normalized word gets a color from HMAC-SHA256 under the key in `secrets/watermark.key`: the last bit of the digest, 1 for green and 0 for red. A passage's score is green occurrences divided by all word occurrences. It is flagged when the score is strictly above the threshold (0.55, in `config/settings.toml`), using exact rational comparison. Watermarking swaps red words for green synonyms from `data/synonyms.json` until the score reaches the 0.56 target, no swaps remain, or 15 minutes pass.

Watermarking and detection share the word rules in `src/wmark/text.py`:

| Step | Rule |
| --- | --- |
| Unicode | NFKC normalization |
| Apostrophes | `’ ‘ ʼ ＇` become `'` |
| Format characters | Unicode category Cf (zero-width characters, soft hyphen, BOM) removed |
| Words | Runs of letters, optionally joined by internal apostrophes (`don't`). Anything else separates words |
| Case | Casefolded (`Book` = `book`) |

Input with no words raises `EmptyInputError`. Watermarked output is the preprocessed text with substitutions applied.

## Milestone 1: calibration and evaluation

```sh
uv run python scripts/collect_passages.py   # raw books -> data/passages/candidates.jsonl
uv run python scripts/split.py              # -> data/splits/ (run once, before any scoring)
uv run python scripts/run.py calibration    # -> results/calibration/run-*/
uv run python scripts/run.py evaluation     # -> results/evaluation/run-*/ (needs frozen = true in settings)
uv run python scripts/report.py results/evaluation/run-<timestamp>
```

Blind review of the outputs used `scripts/build_review_page.py` and `scripts/review_server.py`; the answers are in `results/human-review/`.

Work done after the evaluation is reported separately:

| Command | What it does |
| --- | --- |
| `scripts/threshold_pool.py` | Chooses length-based thresholds (`config/settings_v2.toml`) |
| `scripts/run_v2.py` (with `PYTHONPATH=scripts`) | Reruns evaluation with those thresholds, into `results/post-evaluation/` |
| `scripts/rewrite_tool.py` | Shows word colors for sentence rewriting (`config/settings_v3.toml`, rules in `results/rewrite/PROCEDURE.md`) |
| `scripts/sample_fresh_wm.py`, `scripts/backtest.py` | Draw 20 new passages and rerun word swaps, into `results/backtest/` |
| `scripts/figures.py`, `scripts/export_m1_paper_assets.py` | Report figures and tables (`uv run --group report ...`) |

`results/proxy-review/` and `results/rewrite/review-*` hold earlier AI proxy reviews. They are not the official quality check.

## Milestone 2: detection service

The service wraps the detector and runs only on loopback. To see every control working in one step, run:

```sh
uv run python scripts/service_demo.py   # saves the responses to results/service/demo.json
```

To run it yourself, first create the two demonstration accounts. This prints two tokens once and exits; only their hashes are stored. Save them for the client:

```sh
uv run python scripts/service_server.py --setup
export SUBMITTER_TOKEN=<submitter-01 token>   # from the printed JSON
export AUDITOR_TOKEN=<auditor-01 token>
```

Start it in score mode, or in binary mode with a rate limit:

```sh
uv run python scripts/service_server.py --port 8765 --response-mode score
uv run python scripts/service_server.py --port 8765 --response-mode binary --rate-limit --allowance 20 --window-seconds 60
```

Call it with the client:

```sh
uv run python scripts/service_client.py --server http://127.0.0.1:8765 --token "$SUBMITTER_TOKEN" detect passage.txt
uv run python scripts/service_client.py --server http://127.0.0.1:8765 --token "$AUDITOR_TOKEN" audit --limit 100
```

State lives in `results/service/state.sqlite3`. `--setup` refuses to run twice on the same state; use `--reset` instead, which clears counters and logs and prints new tokens. `--self-check` runs a quick check.

- **Roles.** `submitter-01` may call `POST /v1/detect`. `auditor-01` may call `GET /v1/audit/requests`.
- **Responses.** Score mode returns the green fraction (rounded to 6 decimal places), word counts, and the decision. Binary mode returns only the decision and also hides fractions and word counts from audit output.
- **Logging.** Each request logs account, timestamp, endpoint, outcome, HTTP status, rate-limit status, and for scored requests the word count and decision. Passage text is never logged. Parse errors (`400`, `413`) are rejected before authentication and are not logged.
- **Rate limit.** A fixed window per account, stored in SQLite, so it survives restarts. Each extra account adds its own allowance.

| Status | Meaning |
| --- | --- |
| `200` | Scored |
| `400` | Missing, empty, or malformed body (must be `{"passage": "<string>"}`) |
| `401` | Missing or unknown token |
| `403` | Token's role does not allow this endpoint |
| `413` | Body over 1,048,576 bytes |
| `422` | Passage has no words |
| `429` | Rate limit reached |

## Milestone 2: attacks

Reproduce the saved results. The attacks are deterministic, so only timings change, and the committed review answers are applied again at the end:

```sh
uv run python scripts/m2_freeze.py --check      # verify the frozen inputs in results/attacks/m2-inputs/
uv run python scripts/attack_removal.py         # -> results/attacks/removal/
uv run python scripts/attack_key_forgery.py     # -> results/attacks/key-forgery/
uv run python scripts/attack_query_forgery.py   # -> results/attacks/query-forgery/ (configurations A, B, C)
uv run python scripts/apply_reviews.py --reviewer "Wil Nahra"
```

Each attack directory has a README with its results, and `review/` holds the blind review sheet, its answers, and `key.json`.

Query-access attack code in `src/wmark/attacks/` never reads the key; it only talks to the service. The driver scripts hold the key for setup and scoring. Query-access attacks use `data/synonyms_keyless.json`, which was written without the key and shares no swap with `data/synonyms.json` or the key-forgery records (`tests/test_keyless_synonyms.py` checks this).

**Only for a new review** (after changing an attack so its outputs change): `scripts/attack_removal_review.py`, `scripts/attack_key_forgery_review.py`, and `scripts/attack_query_forgery_review.py` write a fresh blind sheet. This reshuffles the labels and **erases the existing answers**. The reviewer fills in each `Meaning` and `Readable` line with yes or no, then run `apply_reviews.py`. Sheets that are still blank are skipped.

## Layout

| Path | Contents |
| --- | --- |
| `src/wmark/` | Word rules, colors, detector, watermarking, service, and attacks |
| `scripts/` | Pipelines, service, attack drivers, and review tools |
| `tests/` | Unit tests |
| `config/` | `settings.toml` (frozen), `settings_v2.toml` and `settings_v3.toml` (post-evaluation thresholds) |
| `data/` | Source texts, passage pool, splits, `synonyms.json` (for watermarking), and `synonyms_keyless.json` (for query attacks) |
| `results/` | Every saved run, review, and attack output |
| `report/` | Reports, their Typst layout, and figures |
| `secrets/` | Demonstration watermark key |

## Data sources

46 Project Gutenberg books, listed in `data/sources/sources.csv`. Split assignments are in `data/splits/manifest.json`. All are public domain in the U.S. under the Project Gutenberg License.

| Source ID | Title | Author | URL | License |
| --- | --- | --- | --- | --- |
| 1342 | Pride and Prejudice | Jane Austen | https://www.gutenberg.org/cache/epub/1342/pg1342.txt | Public domain in the U.S. |
| 84 | Frankenstein | Mary Shelley | https://www.gutenberg.org/cache/epub/84/pg84.txt | Public domain in the U.S. |
| 2701 | Moby-Dick | Herman Melville | https://www.gutenberg.org/cache/epub/2701/pg2701.txt | Public domain in the U.S. |
| 11 | Alice’s Adventures in Wonderland | Lewis Carroll | https://www.gutenberg.org/cache/epub/11/pg11.txt | Public domain in the U.S. |
| 1661 | The Adventures of Sherlock Holmes | Arthur Conan Doyle | https://www.gutenberg.org/cache/epub/1661/pg1661.txt | Public domain in the U.S. |
| 345 | Dracula | Bram Stoker | https://www.gutenberg.org/cache/epub/345/pg345.txt | Public domain in the U.S. |
| 145 | Middlemarch | George Eliot | https://www.gutenberg.org/cache/epub/145/pg145.txt | Public domain in the U.S. |
| 174 | The Picture of Dorian Gray | Oscar Wilde | https://www.gutenberg.org/cache/epub/174/pg174.txt | Public domain in the U.S. |
| 43 | The Strange Case of Dr. Jekyll and Mr. Hyde | Robert Louis Stevenson | https://www.gutenberg.org/cache/epub/43/pg43.txt | Public domain in the U.S. |
| 1260 | Jane Eyre | Charlotte Brontë | https://www.gutenberg.org/cache/epub/1260/pg1260.txt | Public domain in the U.S. |
| 2554 | Crime and Punishment | Fyodor Dostoevsky | https://www.gutenberg.org/cache/epub/2554/pg2554.txt | Public domain in the U.S. |
| 64317 | The Great Gatsby | F. Scott Fitzgerald | https://www.gutenberg.org/cache/epub/64317/pg64317.txt | Public domain in the U.S. |
| 5200 | The Metamorphosis | Franz Kafka | https://www.gutenberg.org/cache/epub/5200/pg5200.txt | Public domain in the U.S. |
| 1184 | The Count of Monte Cristo | Alexandre Dumas | https://www.gutenberg.org/cache/epub/1184/pg1184.txt | Public domain in the U.S. |
| 1400 | Great Expectations | Charles Dickens | https://www.gutenberg.org/cache/epub/1400/pg1400.txt | Public domain in the U.S. |
| 514 | Little Women | Louisa May Alcott | https://www.gutenberg.org/cache/epub/514/pg514.txt | Public domain in the U.S. |
| 74 | The Adventures of Tom Sawyer | Mark Twain | https://www.gutenberg.org/cache/epub/74/pg74.txt | Public domain in the U.S. |
| 2600 | War and Peace | Leo Tolstoy | https://www.gutenberg.org/cache/epub/2600/pg2600.txt | Public domain in the U.S. |
| 768 | Wuthering Heights | Emily Brontë | https://www.gutenberg.org/cache/epub/768/pg768.txt | Public domain in the U.S. |
| 33 | The Scarlet Letter | Nathaniel Hawthorne | https://www.gutenberg.org/cache/epub/33/pg33.txt | Public domain in the U.S. |
| 46 | A Christmas Carol | Charles Dickens | https://www.gutenberg.org/cache/epub/46/pg46.txt | Public domain in the U.S. |
| 76 | Adventures of Huckleberry Finn | Mark Twain | https://www.gutenberg.org/cache/epub/76/pg76.txt | Public domain in the U.S. |
| 35 | The Time Machine | H. G. Wells | https://www.gutenberg.org/cache/epub/35/pg35.txt | Public domain in the U.S. |
| 120 | Treasure Island | Robert Louis Stevenson | https://www.gutenberg.org/cache/epub/120/pg120.txt | Public domain in the U.S. |
| 45 | Anne of Green Gables | L. M. Montgomery | https://www.gutenberg.org/cache/epub/45/pg45.txt | Public domain in the U.S. |
| 55 | The Wonderful Wizard of Oz | L. Frank Baum | https://www.gutenberg.org/cache/epub/55/pg55.txt | Public domain in the U.S. |
| 205 | Walden | Henry David Thoreau | https://www.gutenberg.org/cache/epub/205/pg205.txt | Public domain in the U.S. |
| 23 | Narrative of the Life of Frederick Douglass | Frederick Douglass | https://www.gutenberg.org/cache/epub/23/pg23.txt | Public domain in the U.S. |
| 1080 | A Modest Proposal | Jonathan Swift | https://www.gutenberg.org/cache/epub/1080/pg1080.txt | Public domain in the U.S. |
| 1952 | The Yellow Wallpaper | Charlotte Perkins Gilman | https://www.gutenberg.org/cache/epub/1952/pg1952.txt | Public domain in the U.S. |
| S05 | A Tale of Two Cities | Charles Dickens | https://www.gutenberg.org/cache/epub/98/pg98.txt | Public domain in the U.S. |
| S10 | Heart of Darkness | Joseph Conrad | https://www.gutenberg.org/cache/epub/219/pg219.txt | Public domain in the U.S. |
| S11 | The War of the Worlds | H. G. Wells | https://www.gutenberg.org/cache/epub/36/pg36.txt | Public domain in the U.S. |
| S18 | Up from Slavery: An Autobiography | Booker T. Washington | https://www.gutenberg.org/cache/epub/2376/pg2376.txt | Public domain in the U.S. |
| S19 | The Voyage of the Beagle | Charles Darwin | https://www.gutenberg.org/cache/epub/944/pg944.txt | Public domain in the U.S. |
| S20 | On the Origin of Species | Charles Darwin | https://www.gutenberg.org/cache/epub/2009/pg2009.txt | Public domain in the U.S. |
| S21 | Life on the Mississippi | Mark Twain | https://www.gutenberg.org/cache/epub/245/pg245.txt | Public domain in the U.S. |
| S22 | An Inquiry into the Nature and Causes of the Wealth of Nations | Adam Smith | https://www.gutenberg.org/cache/epub/3300/pg3300.txt | Public domain in the U.S. |
| S23 | On Liberty | John Stuart Mill | https://www.gutenberg.org/cache/epub/34901/pg34901.txt | Public domain in the U.S. |
| S24 | Second Treatise of Government | John Locke | https://www.gutenberg.org/cache/epub/7370/pg7370.txt | Public domain in the U.S. |
| S25 | The Problems of Philosophy | Bertrand Russell | https://www.gutenberg.org/cache/epub/5827/pg5827.txt | Public domain in the U.S. |
| S26 | Meditations | Marcus Aurelius (tr. Meric Casaubon) | https://www.gutenberg.org/cache/epub/2680/pg2680.txt | Public domain in the U.S. |
| S27 | Essays: First Series | Ralph Waldo Emerson | https://www.gutenberg.org/cache/epub/2944/pg2944.txt | Public domain in the U.S. |
| S28 | The Federalist Papers | Alexander Hamilton, John Jay, James Madison | https://www.gutenberg.org/cache/epub/18/pg18.txt | Public domain in the U.S. |
| S29 | Common Sense | Thomas Paine | https://www.gutenberg.org/cache/epub/147/pg147.txt | Public domain in the U.S. |
| S30 | The Prince | Niccolò Machiavelli (tr. W. K. Marriott) | https://www.gutenberg.org/cache/epub/1232/pg1232.txt | Public domain in the U.S. |

## Contribution statement

### Milestone 1

| Member | Work | Commits |
| --- | --- | --- |
| Rowan Ess | First source list, key generation, early split and first calibration run, first draft of the final report | [c8b9738](https://github.com/Goldbarn/DSAPprojRepo/commit/c8b9738), [260107d](https://github.com/Goldbarn/DSAPprojRepo/commit/260107d), [f052027](https://github.com/Goldbarn/DSAPprojRepo/commit/f052027) |
| Wil Nahra | Second source list including the nonfiction sources, early passage set and split, report edits including the quality-check and false-positive sections, blind human review of the evaluation and calibration outputs | [37c28d8](https://github.com/Goldbarn/DSAPprojRepo/commit/37c28d8), [ed1fa9b](https://github.com/Goldbarn/DSAPprojRepo/commit/ed1fa9b); review answers recorded in [0e23975](https://github.com/Goldbarn/DSAPprojRepo/commit/0e23975), [7f6e766](https://github.com/Goldbarn/DSAPprojRepo/commit/7f6e766) |
| Austin Sternberg | Package setup, detector, watermarker, pipeline scripts, merged data and final split, expanded synonym list, final calibration and evaluation runs, post-evaluation tests, review tools, figures, report editing and PDF | [6512aea](https://github.com/Goldbarn/DSAPprojRepo/commit/6512aea), [bc2165d](https://github.com/Goldbarn/DSAPprojRepo/commit/bc2165d), [8214a75](https://github.com/Goldbarn/DSAPprojRepo/commit/8214a75), [58b4da5](https://github.com/Goldbarn/DSAPprojRepo/commit/58b4da5), [c721687](https://github.com/Goldbarn/DSAPprojRepo/commit/c721687), [7691143](https://github.com/Goldbarn/DSAPprojRepo/commit/7691143), [f72c538](https://github.com/Goldbarn/DSAPprojRepo/commit/f72c538), [cb86b43](https://github.com/Goldbarn/DSAPprojRepo/commit/cb86b43) |

### Milestone 2

| Member | Work | Commits |
| --- | --- | --- |
| Rowan Ess | First version of the detection service: accounts and roles, request logging, persistent rate limiting, response modes, client, and tests; key-access forgery attack with tests and review sheet; query-access forgery under configurations A, B, and C with tests and review sheet; removed leftover Milestone 1 notes | [b40de6b](https://github.com/Goldbarn/DSAPprojRepo/commit/b40de6b), [796b8ff](https://github.com/Goldbarn/DSAPprojRepo/commit/796b8ff), [9bd877c](https://github.com/Goldbarn/DSAPprojRepo/commit/9bd877c), [d2ad3f6](https://github.com/Goldbarn/DSAPprojRepo/commit/d2ad3f6) |
| Wil Nahra | Blind quality review of every attack output: the first 40 (removal, key forgery, query forgery) and the 25 new outputs after the reruns; QA pass on the report draft | [ce51503](https://github.com/Goldbarn/DSAPprojRepo/commit/ce51503), [9cee740](https://github.com/Goldbarn/DSAPprojRepo/commit/9cee740), [8232caf](https://github.com/Goldbarn/DSAPprojRepo/commit/8232caf), [67860b7](https://github.com/Goldbarn/DSAPprojRepo/commit/67860b7), [acfbcdb](https://github.com/Goldbarn/DSAPprojRepo/commit/acfbcdb) |
| Austin Sternberg | Service fixes and HTTP status tests; frozen Milestone 2 inputs and eligibility check; query-access removal attack, driver, runs, and review sheet; merging review answers into the attack records; service demonstration; keyless synonym list and the color-guided query forgery rerun; repository cleanup and README; first drafts of the Milestone 2 report and policy memo | [4e3af94](https://github.com/Goldbarn/DSAPprojRepo/commit/4e3af94), [2fb7993](https://github.com/Goldbarn/DSAPprojRepo/commit/2fb7993), [d1f1959](https://github.com/Goldbarn/DSAPprojRepo/commit/d1f1959), [ad6344f](https://github.com/Goldbarn/DSAPprojRepo/commit/ad6344f), [aeda16f](https://github.com/Goldbarn/DSAPprojRepo/commit/aeda16f), [b0beca0](https://github.com/Goldbarn/DSAPprojRepo/commit/b0beca0), [6e8e7e0](https://github.com/Goldbarn/DSAPprojRepo/commit/6e8e7e0), [1727695](https://github.com/Goldbarn/DSAPprojRepo/commit/1727695), [26a8b8a](https://github.com/Goldbarn/DSAPprojRepo/commit/26a8b8a), [06ac70e](https://github.com/Goldbarn/DSAPprojRepo/commit/06ac70e), [16dd12b](https://github.com/Goldbarn/DSAPprojRepo/commit/16dd12b), [c65d93c](https://github.com/Goldbarn/DSAPprojRepo/commit/c65d93c), [eafc080](https://github.com/Goldbarn/DSAPprojRepo/commit/eafc080), [f3ae0cc](https://github.com/Goldbarn/DSAPprojRepo/commit/f3ae0cc), [0bcd3c6](https://github.com/Goldbarn/DSAPprojRepo/commit/0bcd3c6), [c818ce4](https://github.com/Goldbarn/DSAPprojRepo/commit/c818ce4); drafts in [#11](https://github.com/Goldbarn/DSAPprojRepo/pull/11) |

The Milestone 2 report and policy memo were drafted in [#11](https://github.com/Goldbarn/DSAPprojRepo/pull/11) and reviewed and approved by all three members.
