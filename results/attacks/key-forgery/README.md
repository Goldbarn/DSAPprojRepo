# Key-access forgery

This run uses the frozen 32-byte key and the existing `wmark.watermark.watermark()` pipeline. No detector service requests are needed for key access; all verification is local. The request count is therefore 0, and the 100-request budget is not consumed.

A candidate is fully successful only if it is flagged and one blinded teammate judges both meaning preserved and readable as yes. Until review is complete, these artifacts report detector success separately and mark quality success as pending.

Run `uv run python scripts/attack_key_forgery_review.py` to create the blind review sheet.
