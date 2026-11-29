<!--typst-begin-exclude-->
Keyed Text Watermarking: Milestone 2 Report
============

Rowan Ess, Austin Sternberg, Wil Nahra

https://github.com/Goldbarn/DSAPprojRepo
<!--typst-end-exclude-->

Introduction
------------

Milestone 1 built a keyed word watermark, froze a detection threshold of 0.55, and measured 3 false positives in 150 unmarked evaluation passages. Milestone 2 puts that detector behind a local service with accounts, roles, logging, rate limits, and two response modes, then attacks it. We test removal using detector queries, forgery using the key, and forgery using detector queries under three service configurations. Every setting from Milestone 1 stayed fixed: the key, the threshold, the word-processing rules, and the synonym list. `results/attacks/m2-inputs/` records their SHA-256 fingerprints, and `scripts/m2_freeze.py --check` verifies them.

Service
------------

The service (`src/wmark/service.py`) runs on loopback and accepts a bearer token and a passage. Two demonstration accounts have different roles: `submitter-01` may request detection, and `auditor-01` may read request metadata. Missing or unknown tokens receive `401`, and a valid token used for the wrong role receives `403`. Only token hashes are stored.

Each request is logged with the account, timestamp, endpoint, outcome, HTTP status, and rate-limit status. Passage text is not logged by default, since the log only needs to show who queried and how often, and stored text would be a second copy of possibly personal writing. Score mode returns the green fraction rounded to six decimal places, the word counts, and the decision. The decision itself still uses an exact rational comparison. Binary mode returns only the decision and also removes fractions and word counts from audit output.

Rate limiting uses a per-account fixed window, set to 20 requests per 60 seconds in our experiments. Counters live in SQLite, so a client or service restart does not reset them, which `tests/test_service.py` checks. Separate accounts have separate counters, so an attacker with N accounts gets N times the allowance. Only a global limit or limits on account creation would prevent that.

Attack code is kept apart from the service. The query-access modules (`removal.py`, `query_forgery.py`) never import the key or the color function, and see only HTTP responses. A separate experiment driver resets service state, advances a simulated clock after `429` responses, and records hidden scores for analysis.

Attack setup
------------

Every attack used 100 requests and 15 minutes per passage for each variant or configuration. The three character-change tests shared one budget. Each query-forgery configuration had a separate 100-request preparation budget. All attacks were automated, so no manual editing time was spent, and every run took well under a second of wall-clock time per passage. Each attempt is saved under `results/attacks/` as an `attempts.jsonl` of every request (including rejections), a `result.json`, and the original and final text.

A passage counts as a full success only if the detector gives the target decision and the final text passes a blind quality check. Will Nahra, who did not write the attack code, reviewed all 40 attack outputs: the 15 removal outputs that kept at least one change and all 25 forgery candidates. He saw only the prose, under shuffled labels, without scores, decisions, passage IDs, or configurations. He answered whether the main meaning was preserved and whether the text was readable. Removal outputs were checked against both the original prose and the watermarked starting text. `scripts/apply_reviews.py` merged his answers into the result files.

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

The required removal set starts from the Milestone 1 word-swap outputs. Seven of the 10 are flagged, but none passed the Milestone 1 quality check, so none are eligible and **the required removal rate is not applicable**. As the project requires, we ran every variant on one labeled artificial example: a short sentence watermarked by the driver to 0.571. Only punctuation flipped it to unflagged, and the reviewer judged that output unreadable. It is excluded from all rates.

So that removal could still be measured on usable text, we ran it on the sentence rewrites made after Milestone 1. These are flagged, passed the Milestone 1 review, and 9 of 10 are flagged at 0.55. The rewriting method was chosen after the Milestone 1 evaluation, so these results are reported separately. They started between 0.5625 and 0.5862, only 0.013 to 0.036 above the threshold.

| Variant | Attempted | Detector successes | Passed review | Full successes | Requests (total) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Word substitution | 9 | 1 | 5 of 5 changed | 1 | 123 |
| Letter case | 9 | 0 | none changed | 0 | 36 |
| Punctuation | 9 | 9 | 0 of 9 | 0 | 18 |
| Zero-width and format characters | 9 | 0 | none changed | 0 | 36 |
| Character changes combined | 9 | 9 | 0 of 9 | 0 | 90 |

*Table 2. Supplementary removal at 0.55. Rejected requests: 0 in every row.*

Before running the attacks we predicted from `src/wmark/text.py` that letter case and zero-width characters would have no effect, and both predictions held. The detector casefolds every word, and Unicode category Cf characters are removed before tokenizing, so these edits never change a single word. Punctuation inside a word, by contrast, splits it, because our tokenizer treats a word as a run of letters. `This` becomes `T.h.i.s`, four one-letter words with their own colors. That flipped all 9 passages with only 2 requests each, but every output reads as dotted letters, and the reviewer judged all 9 unreadable. Changed-word counts for punctuation were 479 to 665, since each split word counts as several changes.

Word substitution was query-guided. It tried each synonym from our list and kept a swap only when the returned green fraction dropped. It used 9 to 19 requests per passage, kept changes in 5 of 9 passages (1 to 3 changed words each), and flipped one: `1400-0614`, from *Dracula*, went from 0.58 to unflagged with 3 changed words in 11 requests. All 5 changed outputs kept their meaning against both the original and the watermarked text and stayed readable. The other 8 passages stopped because the list ran out of candidates, not because of the budget. The list was built to swap red words for green ones, so it rarely offers a red replacement for a green word. A larger synonym source would likely remove more, given how close these passages sit to the threshold.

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

This result reflects our substitution method but not the limits of key access. The post-Milestone 1 sentence rewrites were made from these same originals by an AI editor working with the key, so they are keyed forgeries in all but name. At 0.55, 9 of 10 are flagged, and all 10 passed the Milestone 1 review. That would be a keyed forgery rate of 9 of 10, and 4 of 5 on the preselected passages, but the method was designed after seeing the evaluation, so we report it only as supporting evidence.

Forgery with query access
------------

**Color disclosure.** A passage made of one word repeated 1,000 times has a score of exactly 0 or 1. For any threshold from 0 up to (but not including) 1, the decision alone reveals the color: flagged means green, unflagged means red. Our preparation phase opened with two such queries, for `the` and `word`. Both came back unflagged, so both words are red, and binary mode in configuration C revealed this as clearly as the score did in A. Hiding the score does not help because the decision is a one-bit score for these inputs. A minimum total word count does not help either, since repetition can reach any length. A minimum distinct-word count would block the simplest probe, but an attacker who already knows some colors can pad an unknown word with known-red words so that the unknown word alone decides the flag.

**Attack.** In each configuration, the driver reset service state and the attacker started with no learned colors. Preparation spent its 100 requests probing common words first, then words from the five originals and their synonyms, in a fixed order. Editing then tried synonym swaps that replace a red word with one whose learned color is green. A swap was kept if the score rose (A and B) or if the decision flipped to flagged (all three).

| Configuration | Response | Rate limit | Colors learned | Editing requests (rejected) | Changed words | Detector successes | Full successes |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | Score and decision | Off | 98 | 27 (0) | 22 | 0 of 5 | 0 |
| B | Score and decision | 20 per 60 s | 94 | 29 (2) | 22 | 0 of 5 | 0 |
| C | Decision only | 20 per 60 s | 94 | 30 (2) | 0 | 0 of 5 | 0 |

*Table 4. Query-access forgery on the 5 preselected originals. Preparation used 100 requests in each configuration, 4 of them rejected in B and C.*

No configuration produced a flagged output. In A and B, the attack kept 3 to 7 changed words per passage and raised scores by 0.021 to 0.064. The best, `1184-1511`, went from 0.500 to 0.529, still short of 0.55. In C, no single swap flipped a decision, and without scores the attacker had no other signal for progress, so it kept nothing and every final text equals its original. Eight of the ten changed outputs from A and B were judged readable, but because none were flagged, the quality results do not create any successes. The five unchanged C outputs passing review is trivial.

The rate limit cost the attacker time but wasnt not success. In B and C, each 429 response cost one request from the budget, then the driver advanced the simulated clock to the next window. Preparation therefore learned 94 colors instead of 98 and spanned at least five 60-second windows instead of finishing at once. Editing used at most 9 of the 100 requests per passage in every configuration. What limited the attack was the vocabulary it could learn in 100 preparation requests and the synonyms available for those words, not the request allowance. With N accounts, preparation could learn about N times as many colors at the same rate.

**Key versus query access** on the same 5 passages: key access flagged 3 with no queries, and query access flagged none with 127 to 130 queries per configuration. Neither produced a usable forgery. The difference in detector successes comes from coverage. Key access knows every word's color, while our query attacker knew about 95.

Limits and untested cases
------------

Every comparison here rests on at most 9 eligible passages, and the configuration comparison rests on 5, from five books. Zero successes in 5 passages is consistent with a true rate anywhere from 0 to about 52% (exact 95% upper bound), so these results describe these passages and not the attacks in general. Removal was measured only on rewrites that sit just above the threshold, and they come from a post-evaluation method. A single teammate did all quality review, and his repeat judgments of the same texts did not fully agree.

Both query attacks used our own synonym list. That list was built during keyed watermarking to offer green replacements, so it gives the query-forgery attacker words that we already knew, using the key, tend to be green. This favors the attacker, so it does not explain the failure. A strict reading of the rule against reusing keyed watermarking records would require a list built without the key, which we did not test.

We did not test: Cyrillic or other lookalike letters, which NFKC does not fold and which we predict would give a word a new color; probing many words in one query; sentence rewriting with only query access; multiple accounts; or score precision and input-size limits as defenses. Our attacks ran only against our own local service. The color-disclosure weakness applies to any detector that scores fixed per-word colors and reports a decision on arbitrary input. We would describe it to the operator of such a service privately before publishing details or code aimed at it.

Conclusion
------------

On these passages, no attack produced a usable forgery, and removal produced one usable success in 9. That one success needed 3 changed words and 11 queries. The service controls work as designed, but they did not decide these outcomes. Score hiding did not stop color disclosure, and the rate limit added time without stopping anything. What stopped the attacks was readability: both character tricks and our word swaps produce text that a reader rejects. The supplementary evidence points the other way. With the key, sentence rewriting produced 9 flagged, usable forgeries out of 10, and the rewritten passages that removal attacked sat within 0.04 of the threshold. A more capable editor, with the key or with enough queries, would likely succeed at both removal and forgery.

References
------------

- Project Gutenberg (https://www.gutenberg.org). The full source list is in the Milestone 1 report and `README.md`.
