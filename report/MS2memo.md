<!--typst-begin-exclude-->
Policy Memo: Deploying the Keyed Watermark Detector
============

Rowan Ess, Austin Sternberg, Wil Nahra
<!--typst-end-exclude-->

**To:** a hypothetical operator considering the detection service for submitted writing.

Recommendation
------------

We do not recommend using this detector to decide whether an individual person cheated or where a piece of writing came from. It can be useful for an operator to check text that its own watermarking tool produced, but it should not be the basis for misconduct findings or authorship claims.

We would refuse the following uses:

- automatic penalties or judgments based on a flag;
- judging short passages under 100 words with the 0.55 threshold;
- claims about real authorship;
- public or student access to the detector;
- account-specific keys used to trace a document back to an account.

Evidence and limits
------------

The current threshold is 0.55: a passage is flagged only when the green fraction is strictly greater than 55%. In the 150 unmarked public-domain evaluation passages, 3 were incorrectly flagged, for a false-positive rate of 2.0%. A fixed detector and independent, representative samples of this size would put a zero-error upper bound at about 2%; the observed 3-error result gives an approximate 95% interval of 0.4% to 5.7%. Results from passages in the same book may be correlated, so the real uncertainty can be larger.

For an assumed 10,000 unmarked submissions per year, 2.0% means about 200 false flags. The range implied by the interval is roughly 41 to 573. The rate also varied by length: shorter passages were more likely to be flagged. The test books are old public-domain prose, not modern student or workplace writing. Modern, multilingual, highly formatted, or unusually short submissions could behave differently.

The experiment data is small: no more than 10 passages were used for key or removal attacks, and only 5 were used for query-forgery comparisons. It cannot establish that these results will hold for broader populations.

The attacks are relevant. Key disclosure allowed the existing watermarking pipeline to flag 7 of 10 unmarked originals at the detector. Quality review of those candidates is pending, so usable key-forgery success is not yet known. A later sentence-rewriting test in the project produced 8 usable and flagged outputs out of 10, but that test used previously examined passages and cannot be treated as an independent estimate.

Query-access forgery was attempted on 5 originals in three configurations. None reached a flagged result in A, B, or C. Repeated 1000-word queries disclosed fixed colors in all three configurations, even in binary mode. The query candidates have not yet received human review, and quality success remains pending.

The removal experiment was also detector-focused. Punctuation changes can split or separate words and flip a decision, but may produce unreadable text. Letter-case and format-character changes had little or no effect. The usable removal rates still depend on the outstanding human reviews.

Access
------------

Every service request requires an account bearer token. Tokens are random, and the service stores only hashes of them. There are two roles:

- **Submitters** may send text for detection. In score mode, they can see the score and thus improve removal attempts, so binary responses are preferable for ordinary submissions.
- **Auditors** may inspect request metadata but should not receive submitted text or key material.

The watermark key belongs only on the service host and in the operator's controlled key-management process. A person who has it can compute colors and create or remove watermarks.

The detector should not be available to students or the public. Its 20-request-per-minute account limit may help, but it limits each account rather than the whole service. The operator should add a global limit and control account creation. An auditor should investigate repeated probes of one word or many low-variety strings, since those probes reveal word colors.

Retention
------------

We recommend omitting submitted text from ordinary service logs. The stored metadata should include account, time, HTTP status, outcome, and rate-limit status, with optional word or character counts. Binary-mode logs should not include a score or detector counts.

Metadata should be kept for one financial quarter or academic term, plus the appeal window, and then deleted. An auditor and a designated appeal reviewer should be the only people allowed to read it. Each review should itself be logged. Submitted text should remain with the course or office that received it under an existing records policy, rather than being copied into the detector database.

Review and appeal
------------

A person whose text is flagged should be told:

- that the detector was used;
- the threshold and final score;
- the passage word count;
- the known false-positive rate; and
- the limits of what the result establishes.

The person should be able to ask an independent reviewer to rerun the fixed detector on the same text. The reviewer can make a written or oral finding before any other decision is made.

A flag only shows that the text has a green fraction above 55%. It is not enough for a cheating allegation. The case would need separate evidence, such as drafts, revision history, source matches, a discussion about the work, or an admission. A flag may start an inquiry, but it cannot be the only evidence.

Key disclosure
------------

Anyone outside the operator who obtains the key can remove or forge watermarks. The operator should:

1. stop decisions based on the old key;
2. revoke the exposed key and account access;
3. investigate how the key was disclosed;
4. generate a new random key and rewatermark only operator-controlled text;
5. keep the old and new key periods in the audit record; and
6. reopen decisions that relied on flags after the earliest possible exposure.

Earlier flags were also not proof on their own. If the key was disclosed, any later text could be forged, which makes such flags less dependable.

Per-account keys
------------

Giving each account a different key and testing a document against every key could look useful, but it creates serious problems.

- **Tracking:** it turns the service into an account-tracing system and could expose a submitter's identity without notice. That would require a clear legal and policy basis, plus informed consent.
- **Multiple testing:** a set of 100 account keys can produce at least one false match fairly often. Assuming 2% independent false matches, 100 tests give about an 87% chance of at least one match and about two expected false matches. With 1,000 accounts, a false match is nearly certain.
- **Stricter thresholds:** tighter thresholds can reduce false matches, but they can also miss real watermarks. The present small tests do not justify a threshold for account matching.
- **Copying and editing:** copied or paraphrased text can carry a source account's signal, even if the submitter did not create it.
- **Forging:** anyone who learns an account-specific key or its colors could make text appear to match that account.
- **Ambiguous matches:** about half of words are green under any fixed-key scheme. Ordinary writing may match several keys, so the highest-scoring account is not necessarily the source.

A per-account match cannot reliably identify a person and should not be used for decisions about them.
