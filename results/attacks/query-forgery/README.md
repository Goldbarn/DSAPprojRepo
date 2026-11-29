# Query-access forgery

Configurations A, B, and C reset service state and clear learned colors independently. The query attack module receives no key or color function and learns colors only through repeated-word responses.

- A: score plus decision, rate limit disabled
- B: score plus decision, 20 requests per 60-second simulated window
- C: decision only, 20 requests per 60-second simulated window

Preparation has a separate 100-request budget. Each eligible passage has a separate 100-request, 900-second editing budget. Will Nahra blind-reviewed all 15 final candidates (`review/`), and `scripts/apply_reviews.py` merged the answers into each `result.json` and `report.json`.

## Results

| Configuration | Detector successes | Meaning kept and readable | Full successes |
| --- | ---: | ---: | ---: |
| A | 0/5 | 4/5 | 0 |
| B | 0/5 | 4/5 | 0 |
| C | 0/5 | 5/5 | 0 |

`46-0155` was judged unreadable in A and B. No candidate reached the threshold, so no query forgery was a full success.
