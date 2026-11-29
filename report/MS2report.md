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

The query attacks also reuse nothing learned with the key. Our watermarking synonym list was chosen while looking at word colors, so the query attacks use a separate list, `data/synonyms_keyless.json`. It was written from general vocabulary without the key, and every pair that also appears in the keyed list or the key-forgery swaps was then removed. A test checks that the two share no swap.

Attack setup
------------

Every attack used 100 requests and 15 minutes per passage for each variant or configuration. The three character-change tests shared one budget. Each query-forgery configuration had a separate 100-request preparation budget. All attacks were automated, so no manual editing time was spent, and every run took well under a second of wall-clock time per passage. Simulated time counts only the wait for a rate-limit window to reset. Each attempt is saved under `results/attacks/` as an `attempts.jsonl` of every request (including rejections), a `result.json`, and the original and final text.

A passage counts as a full success only if the detector gives the target decision and the final text passes a blind quality check. Wil Nahra, who did not write the attack code, reviewed every attack output that changed the text. He saw only the prose, under shuffled labels, without scores, decisions, passage IDs, or configurations. He answered whether the main meaning was preserved and whether the text was readable. Removal outputs were checked against both the original prose and the watermarked starting text. Ten removal outputs were word-for-word identical to texts he had already reviewed, so his earlier answers were reused for those. `scripts/apply_reviews.py` merged his answers into the result files. Every reviewed output kept its meaning, so readability decided every result.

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

The required removal set starts from the Milestone 1 word-swap outputs. Seven of the 10 are flagged, but none passed the Milestone 1 quality check, so none are eligible and **the required removal rate is not applicable**. As the project requires, we ran every variant on one labeled artificial example: a short sentence watermarked by the driver to 0.571. Word substitution (6 requests) and punctuation (2 requests) both flipped it to unflagged, but the reviewer judged both outputs unreadable. It is excluded from all rates.

So that removal could still be measured on usable text, we ran it on the sentence rewrites made after Milestone 1. These are flagged, passed the Milestone 1 review, and 9 of 10 are flagged at 0.55. The rewriting method was chosen after the Milestone 1 evaluation, so these results are reported separately. They started between 0.5625 and 0.5862, only 0.013 to 0.036 above the threshold.

| Variant | Attempted | Detector successes | Passed review | Full successes | Requests (total) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Word substitution | 9 | 9 | 8 of 9 | **8** | 83 |
| Letter case | 9 | 0 | none changed | 0 | 36 |
| Punctuation | 9 | 9 | 0 of 9 | 0 | 18 |
| Zero-width and format characters | 9 | 0 | none changed | 0 | 36 |
| Character changes combined | 9 | 9 | 0 of 9 | 0 | 90 |

*Table 2. Supplementary removal at 0.55. Rejected requests: 0 in every row.*

Before running the attacks we predicted from `src/wmark/text.py` that letter case and zero-width characters would have no effect, and both predictions held. The detector casefolds every word, and Unicode category Cf characters are removed before tokenizing, so these edits never change a single word. Punctuation inside a word, by contrast, splits it, because our tokenizer treats a word as a run of letters. `This` becomes `T.h.i.s`, four one-letter words with their own colors. That flipped all 9 passages with only 2 requests each, but every output reads as dotted letters, and the reviewer judged all 9 unreadable. Changed-word counts for punctuation were 479 to 665, since each split word counts as several changes.

Word substitution was query-guided. It tried each synonym from the keyless list and kept a swap only when the returned green fraction dropped. It flipped all 9 passages, changing 2 to 8 words and using 4 to 14 requests each, 83 in total. The reviewer judged 8 of the 9 readable, with meaning kept against both texts, so **the supplementary removal rate is 8 of 9**. The exception, `2554-0062` from *Crime and Punishment*, needed 6 changed words. A handful of swaps was enough because these passages sat so close to the threshold.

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

This result says more about our substitution method than about what key access allows. The post-Milestone 1 sentence rewrites were made from these same originals by an AI editor working with the key, so they are keyed forgeries in all but name. At 0.55, 9 of 10 are flagged, and all 10 passed the Milestone 1 review. That would be a keyed forgery rate of 9 of 10, and 4 of 5 on the preselected passages, but the method was designed after seeing the evaluation, so we report it only as supporting evidence.

Forgery with query access
------------

**Color disclosure.** A passage made of one word repeated 1,000 times has a score of exactly 0 or 1. For any threshold from 0 up to (but not including) 1, the decision alone reveals the color: flagged means green, unflagged means red. Our preparation phase opened with two such queries, for `the` and `word`. Both came back unflagged, so both words are red, and binary mode in configuration C revealed this as clearly as the score did in A. Hiding the score does not help because the decision is a one-bit score for these inputs. A minimum total word count does not help either, since repetition can reach any length. A minimum distinct-word count would block the simplest probe, but an attacker who already knows some colors can pad an unknown word with known-red words so that the unknown word alone decides the flag.

**Attack.** In each configuration, the driver reset service state and the attacker started with no learned colors. Preparation spent its 100 requests probing the words in the five originals that have a synonym in the keyless list, along with those synonyms. Editing then walked through each passage. Whenever a red word had a synonym whose words were all green, it made the swap, probing any unknown color with the passage's own budget. After each swap it submitted the text once, only to see whether it was flagged yet, and it stopped as soon as it was. Because the attacker never needs the score, it behaves the same in all three configurations. Colors learned on one passage were reused on the next.

| Configuration | Response | Rate limit | Editing requests (rejected) | Changed words | Simulated wait: preparation / editing | Flagged | Full successes |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | Score and decision | Off | 172 (0) | 59 | 0 / 0 min | 2 of 5 | 0 |
| B | Score and decision | 20 per 60 s | 185 (9) | 59 | 4 / 9 min | 2 of 5 | 0 |
| C | Decision only | 20 per 60 s | 185 (9) | 59 | 4 / 9 min | 2 of 5 | 0 |

*Table 4. Query-access forgery on the 5 preselected originals. Preparation used 100 requests in each configuration (4 rejected in B and C). Wall-clock time was under a second per passage.*

All three configurations flagged the same 2 passages with the same final texts: `1184-1511` went from 0.500 to 0.558 with 6 changed words, and `345-0233` from 0.497 to 0.551 with 10. The other 3 stopped at 0.465 to 0.536, when no learned red-to-green swap was left, after 13 to 84 editing requests each. They were limited by the synonym list, not the budget. Preparation learned 98 colors in A and 94 in B and C, and the attacker knew about 206 by the end of editing. The reviewer saw these 5 texts three times each under different labels and answered the same way every time: meaning kept, not readable. So **no configuration produced a usable forgery**. The swaps the list allows, such as `and` to `plus`, made the prose read oddly long before the score reached 0.55.

Hiding the score made no difference: the attacker learned colors from decisions alone and only ever asked whether the text was flagged. The rate limit cost time but not success. In B and C, each `429` used one request from the budget, and the attacker then waited for the next window: 4 simulated minutes during preparation and 9 during editing. With N accounts the attacker could learn colors N times as fast.

**Key versus query access** on the same 5 passages: key access flagged 3 (`46-0155`, `345-0233`, `S05-0533`) with no queries, and query access flagged 2 (`1184-1511`, `345-0233`) with 272 to 285 requests per configuration, counting preparation. Each method found swaps the other did not, because they used different synonym lists. Neither produced a usable forgery: every flagged output from both was judged unreadable.

Limits and untested cases
------------

Every comparison here rests on at most 9 eligible passages, and the configuration comparison rests on 5, from five books. With so few passages the uncertainty is wide: 8 of 9 usable removals is consistent with a true rate anywhere from about 52% to nearly 100%, and 0 of 5 usable forgeries with anywhere from 0 to about 52% (exact 95% intervals). These results describe these passages and not the attacks in general. Removal was measured only on rewrites that sit just above the threshold, and they come from a post-evaluation method. A single teammate did all quality review, and his repeat judgments of the same texts did not fully agree.

The keyless synonym list was written for this project with an AI assistant, from general vocabulary and without the key. Removing its overlap with the keyed list cut query forgery from 5 of 5 flagged to 2 of 5, so these results depend heavily on the list. It also favors easy swaps such as `and` to `plus` that can hurt readability.

We did not test: Cyrillic or other lookalike letters, which NFKC does not fold and which we predict would give a word a new color; probing many words in one query; sentence rewriting with only query access; multiple accounts; or score precision and input-size limits as defenses. Our attacks ran only against our own local service. The color-disclosure weakness applies to any detector that scores fixed per-word colors and reports a decision on arbitrary input. We would describe it to the operator of such a service privately before publishing details or code aimed at it.

Conclusion
------------

On these passages, removal was easy and forgery was not. With query access alone, a few word swaps unflagged 8 of 9 usable watermarked rewrites while keeping them readable, using at most 14 queries each. Forgery failed for every method we ran: key access and query access both reached the flag on some passages, but always with prose a reader rejected. The service controls work as designed, but they did not decide these outcomes. Score hiding does not hide colors, since configuration C matched A exactly, and the rate limit only adds time. What stopped forgery was readability, and that limit belongs to our synonym lists, not to the watermark. Sentence rewriting with the key produced 9 flagged, readable forgeries out of 10, so a more capable editor would likely succeed.

References
------------

- Project Gutenberg (https://www.gutenberg.org). The full source list is in the Milestone 1 report and `README.md`.
