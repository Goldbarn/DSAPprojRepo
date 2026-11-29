# Query-access forgery

Configurations A, B, and C reset service state and clear learned colors independently. The query attack module receives no key or color function and learns colors only through repeated-word responses.

- A: score plus decision, rate limit disabled
- B: score plus decision, 20 requests per 60-second simulated window
- C: decision only, 20 requests per 60-second simulated window

Synonyms come from `data/synonyms_keyless.json`, written without the key. Preparation has a separate 100-request budget. Each eligible passage has a separate 100-request, 900-second editing budget. Simulated seconds count only waiting for the rate-limit window to reset. A forgery counts as a full success only after the blind review in `review/` marks it as keeping its meaning and readable. Merge the review with `scripts/apply_reviews.py`.

| Configuration | Flagged | Preparation requests (rejected) | Editing requests (rejected) | Changed words | Simulated seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 2 of 5 | 100 (0) | 172 (0) | 59 | 0 |
| B | 2 of 5 | 100 (4) | 185 (9) | 59 | 780 |
| C | 2 of 5 | 100 (4) | 185 (9) | 59 | 780 |

Wil Nahra blind-reviewed all 15 outputs. Every one kept its meaning and none was judged readable, so there are **0 full successes** in every configuration, including the 2 flagged passages (`1184-1511`, `345-0233`).
