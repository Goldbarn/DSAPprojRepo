<!--typst-begin-exclude-->
Policy Memo: Deploying the Keyed Watermark Detector
============

Rowan Ess, Austin Sternberg, Wil Nahra
<!--typst-end-exclude-->

**To:** a hypothetical operator considering the detection service for submitted writing.

Recommendation
------------

Do not deploy the detector to make decisions about individual people. A flag from this service may be used only to check whether text came from the operator's own watermarking tool, as one input to a human review. It must never be treated as proof of authorship or misconduct on its own.

We would refuse these uses: automatic penalties or grade changes from a flag; flags on short passages (under 100 words) with the 0.55 threshold; claims about who wrote a text; open public access to the detector; and per-account keys used to identify submitters (see the last section).

Evidence and its limits
------------

The frozen threshold is 0.55: a passage is flagged when more than 55% of its word occurrences are green. On 150 unmarked public-domain evaluation passages it wrongly flagged 3 (2.0%). With an exact 95% interval of 0.4% to 5.7%, and an assumed 10,000 unmarked submissions a year, that means about 200 false flags a year, or between 41 and 573. The rate depends on length: in larger samples it was about 5% for passages under 100 words and 0.2% for long passages. A larger pool of 19,558 passages gave 2.04%.

All of these passages come from older public-domain books, and passages from the same book are not independent. Student essays, modern prose, non-native writing, and formulaic text such as lab reports may score differently, and we did not test any of them. Before deployment, the operator must measure the false-positive rate on consented, unwatermarked samples of the intended submissions.

The attacks show the detector cannot be relied on in either direction. With the key, sentence rewriting made 9 of 10 unmarked passages flag while staying readable. Watermarked passages sat within 0.04 of the threshold, and a 3-word change removed one in 11 queries. Our weaker attacks failed only because their output was unreadable or their vocabulary was small, which a determined attacker can fix. Any detector query reveals a word's color by repetition, even when only the decision is returned. These results come from at most 10 passages per attack.

Access
------------

The service authenticates every request with a random bearer token and stores only token hashes. Each account has one role, checked on every call:

- **Submitters** (the operator's staff who handle a submission) may request detection. They should receive the decision only, since the score speeds up removal and forgery.
- **Auditors** (a small named group, separate from submitters) may read request metadata, but never submitted text or the key.
- **The key** stays on the service host, readable only by the service process. No person or client should hold it, because anyone who can compute colors can forge a watermark.

The detector must not be open to students or the public. Each account is rate-limited (20 requests per minute in our tests) with counters that survive restarts. Per-account limits scale with the number of accounts, so the operator should also apply a global limit and control account creation. Repeated single-word or low-variety submissions should alert an auditor, since that is how colors are learned.

Retention
------------

The service logs the account, timestamp, endpoint, outcome, HTTP status, rate-limit status, word count, and decision. It does not log passage text. We recommend keeping this metadata for one academic term plus the appeal window, then deleting it, and keeping any records tied to an open appeal until it closes. These periods are our proposal, not a measured requirement. Only auditors and the appeal reviewer may read the logs, and each read should itself be logged. Submitted text should be held only by the course or office that received it, under its existing records policy, and not copied into the detection service.

Review and appeal
------------

Anyone whose work is flagged must be told that a flag occurred, the threshold, their passage's score, its word count, and the known false-positive rate for that length. They must be able to ask an independent reviewer to rerun the fixed detector on the same text, and to answer in writing or in person before any decision.

A flag alone shows only that a text has more green words than 55% of its words. A cheating allegation needs independent evidence that the person submitted work they did not write, for example drafts and revision history, source matches, or a conversation about the work. The flag can prompt that inquiry, but it must not be the only evidence. Without other evidence, the case closes in the student's favor.

Key disclosure
------------

If anyone outside the service obtains the key, they can forge or remove the watermark at will. The operator should:

1. Stop issuing decisions under the old key and revoke its service access.
2. Generate a new random key, rewatermark only content the operator still controls, and log the change with a date.
3. Treat every flag after the earliest possible exposure as unreliable. Notify affected people and reopen any decision that relied on a flag.
4. Review earlier flags too: even before the disclosure, a flag was never proof, and a leaked key lets someone fabricate evidence after the fact.
5. Find how the key was exposed before deploying the new one.

Per-account watermark keys
------------

The proposal is to give every account its own key, watermark its output under that key, and test a document against all keys to find which account produced it. We advise against it.

- **Tracking.** It turns the service into a system for tracing text to people. Anyone who receives text from a user could have it traced without that user's knowledge, which needs a legal basis and consent that this proposal does not provide.
- **Multiple testing.** Each key is a separate test with roughly a 2% chance of flagging unrelated human text. Testing one document against 100 keys, assuming independent tests, would match at least one key about 87% of the time (one minus 0.98 to the 100th power), and would give about two false matches on average. With 1,000 accounts a false match is nearly certain. Stricter per-key thresholds reduce this but also miss real watermarks, and our tests were too small to set them.
- **Copying.** A person who copies or paraphrases watermarked text carries the original account's watermark, so a match points at the source, not the person who submitted it.
- **Forgery.** Anyone who learns an account's colors, by repetition queries or a leaked key, can make text match that account and frame its owner.
- **False matches between accounts.** About half of all words are green under any key, so common writing can partly match many keys at once, and the highest-scoring key is not necessarily the right one.

A match under this scheme cannot identify a person reliably enough for any decision about them.
