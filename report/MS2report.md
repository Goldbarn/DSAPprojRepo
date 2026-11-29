<!--typst-begin-exclude-->
Keyed Text Watermarking: Milestone 2 Report
============

Rowan Ess, Austin Sternberg, Wil Nahra

https://github.com/Goldbarn/DSAPprojRepo
<!--typst-end-exclude-->

Introduction
------------

Milestone 1 built a keyed word watermark, froze a detection threshold of 0.55, and measured 3 false positives in 150 unmarked evaluation passages. Milestone 2 puts that detector behind a local service with accounts, roles, logging, rate limits, and two response modes, then attacks it. We test removal using detector queries, forgery using the key, and forgery using detector queries under three service configurations. Every setting from Milestone 1 stayed fixed: the key, the threshold, and the word-processing rules. `results/attacks/m2-inputs/` records their SHA-256 fingerprints, and `scripts/m2_freeze.py --check` verifies them.

Service
------------

The service (`src/wmark/service.py`) runs on loopback and accepts a bearer token and a passage. Two demonstration accounts have different roles: `submitter-01` may request detection, and `auditor-01` may read request metadata. Missing or unknown tokens receive `401`, and a valid token used for the wrong role receives `403`. Only token hashes are stored.

Each request is logged with the account, timestamp, endpoint, outcome, HTTP status, and rate-limit status. Passage text is not logged by default, since the log only needs to show who queried and how often, and stored text would be a second copy of possibly personal writing. Score mode returns the green fraction rounded to six decimal places, the word counts, and the decision. The decision itself still uses an exact rational comparison. Binary mode returns only the decision and also removes fractions and word counts from audit output.

Rate limiting uses a per-account fixed window, set to 20 requests per 60 seconds in our experiments. Counters live in SQLite, so a client or service restart does not reset them. `scripts/service_demo.py` shows each control over HTTP and saves the responses to `results/service/demo.json`: an unknown token gets `401`, each role gets `403` on the other role's endpoint, the 21st request in a minute gets `429`, and it still gets `429` after the service restarts. Separate accounts have separate counters, so an attacker with N accounts gets N times the allowance. Only a global limit or limits on account creation would prevent that.

Attack code is kept apart from the service. The query-access modules (`removal.py`, `query_forgery.py`) never import the key or the color function, and see only HTTP responses. A separate experiment driver resets service state, advances a simulated clock after `429` responses, and records hidden scores for analysis.

The query attacks also reuse nothing learned with the key. Our watermarking synonym list was chosen while looking at word colors, so the query attacks use a separate list, `data/synonyms_keyless.json`, written from general vocabulary without the key.

Attack setup
------------

Every attack used 100 requests and 15 minutes per passage for each variant or configuration. The three character-change tests shared one budget. Each query-forgery configuration had a separate 100-request preparation budget. All attacks were automated, so no manual editing time was spent, and every run took well under a second of wall-clock time per passage. Simulated time counts only the wait for a rate-limit window to reset. Each attempt is saved under `results/attacks/` as an `attempts.jsonl` of every request (including rejections), a `result.json`, and the original and final text.

A passage counts as a full success only if the detector gives the target decision and the final text passes a blind quality check. Wil Nahra, who did not write the attack code, reviews every attack output that changed the text. He sees only the prose, under shuffled labels, without scores, decisions, passage IDs, or configurations. He answers whether the main meaning was preserved and whether the text is readable. Removal outputs are checked against both the original prose and the watermarked starting text. `scripts/apply_reviews.py` merges his answers into the result files. **[Review of the 20 removal and 15 query-forgery outputs is pending; numbers marked "pending" will be filled in from it.]**

Eligibility was recomputed at 0.55 from the frozen inputs:

| Attack | Starting text | Eligible |
| --- | --- | --- |
| Removal | Milestone 1 word-swap outputs | 0 of 10 |
| Removal, supplementary | Post-Milestone 1 sentence rewrites | 9 of 10 |
| Key forgery | Unmarked originals | 10 of 10 |
| Query forgery | The 5 preselected originals | 5 of 5 |

*Table 1. Eligibility at the frozen threshold of 0.55.*

No original was already flagged, so no false positives were excluded from the forgery denominators.

Removal with query access
------------

The required removal set starts from the Milestone 1 word-swap outputs. Seven of the 10 are flagged, but none passed the Milestone 1 quality check, so none are eligible and **the required removal rate is not applicable**. As the project requires, we ran every variant on one labeled artificial example: a short sentence watermarked by the driver to 0.571. Word substitution (6 requests) and punctuation (2 requests) both flipped it to unflagged. It is excluded from all rates.

So that removal could still be measured on usable text, we ran it on the sentence rewrites made after Milestone 1. These are flagged, passed the Milestone 1 review, and 9 of 10 are flagged at 0.55. The rewriting method was chosen after the Milestone 1 evaluation, so these results are reported separately. They started between 0.5625 and 0.5862, only 0.013 to 0.036 above the threshold.

| Variant | Attempted | Detector successes | Passed review | Full successes | Requests (total) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Word substitution | 9 | 9 | pending | pending | 99 |
| Letter case | 9 | 0 | none changed | 0 | 36 |
| Punctuation | 9 | 9 | pending | pending | 18 |
| Zero-width and format characters | 9 | 0 | none changed | 0 | 36 |
| Character changes combined | 9 | 9 | pending | pending | 90 |

*Table 2. Supplementary removal at 0.55. Rejected requests: 0 in every row.*

Before running the attacks we predicted from `src/wmark/text.py` that letter case and zero-width characters would have no effect, and both predictions held. The detector casefolds every word, and Unicode category Cf characters are removed before tokenizing, so these edits never change a single word. Punctuation inside a word, by contrast, splits it, because our tokenizer treats a word as a run of letters. `This` becomes `T.h.i.s`, four one-letter words with their own colors. That flipped all 9 passages with only 2 requests each, but every output reads as dotted letters. In the earlier review of these same outputs, all 9 were judged unreadable. Changed-word counts for punctuation were 479 to 665, since each split word counts as several changes.

Word substitution was query-guided. It tried each synonym from the keyless list and kept a swap only when the returned green fraction dropped. It flipped all 9 passages, changing 2 to 8 words and using 6 to 17 requests each. Since these passages sat so close to the threshold, a few swaps from green words to red ones were enough. Whether the edited text still reads well is the open question for the review.

Forgery with the key
------------

Key access lets the attacker compute every color locally, so this attack used no service requests. We ran the Milestone 1 watermarking procedure, unchanged, on all 10 unmarked originals. Because nothing changed, the 10 outputs are byte-identical to the Milestone 1 word-swap outputs.

| Set | Eligible | Detector successes | Meaning kept | Readable | Full successes |
| --- | ---: | ---: | ---: | ---: | ---: |
| All 10 | 10 | 7 | 10 | 1 | 0 |
| The 5 preselected | 5 | 3 | 5 | 1 | 0 |

*Table 3. Key-access forgery at 0.55. Changed words per passage: 6 to 29, 175 in total.*

Six candidates reached the 0.56 target and one more ended flagged at 0.551. The only output judged readable, `1184-1511` from *The Count of Monte Cristo*, made just 5 swaps and stayed unflagged at 0.544. Every flagged output was unreadable, so the keyed forgery success rate is 0 of 10, and 0 of 5 on the preselected passages.

The reviewer had already judged these exact texts in Milestone 1, under different labels. Two of the 20 judgments changed: `2600-1571` went from meaning not preserved to preserved, and `1184-1511` from unreadable to readable. Neither change affects a success count, but it shows that one reviewer on one pass is not a precise instrument.

This result reflects our substitution method, not the limits of key access. The post-Milestone 1 sentence rewrites were made from these same originals by an AI editor working with the key, so they are keyed forgeries in all but name. At 0.55, 9 of 10 are flagged, and all 10 passed the Milestone 1 review. That would be a keyed forgery rate of 9 of 10, and 4 of 5 on the preselected passages, but the method was designed after seeing the evaluation, so we report it only as supporting evidence.

Forgery with query access
------------

**Color disclosure.** A passage made of one word repeated 1,000 times has a score of exactly 0 or 1. For any threshold from 0 up to (but not including) 1, the decision alone reveals the color: flagged means green, unflagged means red. Our preparation phase opened with two such queries, for `the` and `word`. Both came back unflagged, so both words are red, and binary mode in configuration C revealed this as clearly as the score did in A. Hiding the score does not help because the decision is a one-bit score for these inputs. A minimum total word count does not help either, since repetition can reach any length. A minimum distinct-word count would block the simplest probe, but an attacker who already knows some colors can pad an unknown word with known-red words so that the unknown word alone decides the flag.

**Attack.** In each configuration, the driver reset service state and the attacker started with no learned colors. Preparation spent its 100 requests probing the words in the five originals that have a synonym in the keyless list, along with those synonyms. Editing then walked through each passage. Whenever a red word had a synonym whose words were all green, it made the swap, probing any unknown color with the passage's own budget. After each swap it submitted the text once, only to see whether it was flagged yet, and it stopped as soon as it was. Because the attacker never needs the score, it behaves the same in all three configurations. Colors learned on one passage were reused on the next.

| Configuration | Response | Rate limit | Editing requests (rejected) | Changed words | Simulated time | Flagged | Full successes |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | Score and decision | Off | 180 (0) | 75 | 0 min | 5 of 5 | pending |
| B | Score and decision | 20 per 60 s | 192 (9) | 75 | 13 min | 5 of 5 | pending |
| C | Decision only | 20 per 60 s | 192 (9) | 75 | 13 min | 5 of 5 | pending |

*Table 4. Query-access forgery on the 5 preselected originals. Preparation used 100 requests in each configuration (4 rejected in B and C). Simulated time covers preparation and editing.*

Every configuration flagged all 5 passages with the same final texts, so the 15 outputs under review are 5 texts seen three times. Scores rose from 0.374 to 0.500 at the start to 0.551 to 0.558 at the end, with 6 to 25 changed words and 15 to 74 editing requests per passage. Preparation learned 98 colors in A and 94 in B and C. By the end of editing the attacker knew about 200.

Hiding the score made no difference: the attacker learned colors from decisions alone and only ever asked whether the text was flagged. The rate limit cost time but not success. In B and C, each `429` used one request from the budget, and the attacker then had to wait for the next window, which added 13 simulated minutes per configuration. With N accounts the attacker could learn colors N times as fast.

**Key versus query access** on the same 5 passages: key access flagged 3 with no queries, and query access flagged all 5 with 280 to 292 requests per configuration, counting preparation. The query attacker did better because it was willing to make more swaps, using a different synonym list. Whether either produced a usable forgery depends on readability: the keyed outputs were judged unreadable, and the query outputs are pending review.

Limits and untested cases
------------

Every comparison here rests on at most 9 eligible passages, and the configuration comparison rests on 5, from five books. With 5 passages, even 5 of 5 is consistent with a true rate as low as about 48% (exact 95% lower bound), so these results describe these passages, not the attacks in general. Removal was measured only on rewrites that sit just above the threshold, and they come from a post-evaluation method. A single teammate does all quality review, and his repeat judgments of the same texts did not fully agree.

The keyless synonym list was written for this project with an AI assistant, from general vocabulary and without the key. It favors common words (for example `and` to `plus`, `the` to `this`) that are easy to swap but can hurt readability. A different list would give different results.

We did not test: Cyrillic or other lookalike letters, which NFKC does not fold and which we predict would give a word a new color; probing many words in one query; sentence rewriting with only query access; multiple accounts; or score precision and input-size limits as defenses. Our attacks ran only against our own local service. The color-disclosure weakness applies to any detector that scores fixed per-word colors and reports a decision on arbitrary input. We would describe it to the operator of such a service privately before publishing details or code aimed at it.

Conclusion
------------

On these passages, the detector was easy to fool. Query access alone was enough to unflag all 9 watermarked rewrites with 2 to 8 changed words, and to flag all 5 unmarked originals, even when the service showed only the decision. The service controls work as designed, but they did not stop either attack: score hiding does not hide colors, and the rate limit only adds time. What remains to decide each success is readability, which the pending review will settle. **[Update this paragraph once the review is in.]**

References
------------

- Project Gutenberg (https://www.gutenberg.org). The full source list is in the Milestone 1 report and `README.md`.
