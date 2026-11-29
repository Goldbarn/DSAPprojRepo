"""Authenticated local detector service with persistent rate limiting."""

import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Type

from wmark.color import load_key
from wmark.detector import EmptyInputError, detect
from wmark.storage import Account, Storage


# Binary mode returns only a decision, so its audit output also drops the score and the detector's word count.
BINARY_HIDDEN_AUDIT_FIELDS = ("green_fraction", "word_count")


@dataclass(frozen=True)
class ServiceResponse:
    status: int
    body: dict
    headers: dict[str, str]


class DetectorService:
    def __init__(
        self,
        db_path: Path,
        key_path: Path,
        threshold: float,
        response_mode: str = "score",
        rate_limit_enabled: bool = True,
        allowance: int = 20,
        window_seconds: int = 60,
        now: Callable[[], float] = time.time,
    ) -> None:
        if response_mode not in ("score", "binary"):
            raise ValueError("response_mode must be score or binary")
        if allowance < 1:
            raise ValueError("allowance must be positive")
        if window_seconds < 1:
            raise ValueError("window_seconds must be positive")

        self.storage = Storage(db_path)
        self.key = load_key(key_path)
        self.threshold = threshold
        self.response_mode = response_mode
        self.rate_limit_enabled = rate_limit_enabled
        self.allowance = allowance
        self.window_seconds = window_seconds
        self.now = now

    def close(self) -> None:
        self.storage.close()

    def authenticate(self, token: str | None) -> tuple[object | None, ServiceResponse | None]:
        if not token:
            return None, ServiceResponse(401, {"error": "authentication required"}, {})
        account = self.storage.account_for_token(token)
        if account is None:
            return None, ServiceResponse(401, {"error": "invalid credential"}, {})
        return account, None

    def detect(self, token: str | None, passage: str) -> ServiceResponse:
        account, error = self.authenticate(token)
        if error:
            self.storage.log_request(
                "anonymous",
                "/v1/detect",
                "rejected_auth",
                error.status,
                "disabled",
            )
            return error
        if account.role != "submitter":
            self.storage.log_request(
                account.account_id,
                "/v1/detect",
                "rejected_authorization",
                403,
                "disabled",
            )
            return ServiceResponse(403, {"error": "submitter role required"}, {})

        if not isinstance(passage, str):
            self.storage.log_request(
                account.account_id,
                "/v1/detect",
                "rejected_malformed",
                400,
                "disabled",
            )
            return ServiceResponse(400, {"error": "passage must be a string"}, {})

        if self.rate_limit_enabled:
            now = int(self.now())
            allowed, remaining, reset_at = self.storage.consume_request(
                account.account_id,
                now,
                self.allowance,
                self.window_seconds,
            )
            headers = {
                "X-RateLimit-Limit": str(self.allowance),
                "X-RateLimit-Remaining": str(remaining),
                "X-RateLimit-Reset": str(reset_at),
            }
            if not allowed:
                self.storage.log_request(
                    account.account_id,
                    "/v1/detect",
                    "rejected_rate_limit",
                    429,
                    "rejected",
                )
                return ServiceResponse(429, {"error": "rate limit exceeded"}, headers)
        else:
            headers = {
                "X-RateLimit-Limit": "disabled",
                "X-RateLimit-Remaining": "disabled",
                "X-RateLimit-Reset": "disabled",
            }

        try:
            result = detect(passage, self.key, self.threshold)
        except EmptyInputError:
            self.storage.log_request(
                account.account_id,
                "/v1/detect",
                "rejected_empty",
                422,
                "allowed" if self.rate_limit_enabled else "disabled",
            )
            return ServiceResponse(422, {"error": "input contains no words"}, headers)

        decision = "flagged" if result.flagged else "unflagged"
        if self.response_mode == "binary":
            body = {"decision": decision}
            logged_fraction = None
            logged_decision = decision
        else:
            body = {
                "green_fraction": round(result.green_fraction, 6),
                "green": result.green,
                "total": result.total,
                "distinct": result.distinct,
                "decision": decision,
            }
            logged_fraction = round(result.green_fraction, 6)
            logged_decision = decision

        self.storage.log_request(
            account.account_id,
            "/v1/detect",
            "allowed",
            200,
            "allowed" if self.rate_limit_enabled else "disabled",
            word_count=result.total,
            decision=logged_decision,
            green_fraction=logged_fraction,
        )
        return ServiceResponse(200, body, headers)

    def audit(self, token: str | None, limit: int = 100, account_id: str | None = None) -> ServiceResponse:
        account, error = self.authenticate(token)
        if error:
            self.storage.log_request("anonymous", "/v1/audit/requests", "rejected_auth", error.status, "not_applicable")
            return error
        if account.role != "auditor":
            self.storage.log_request(
                account.account_id, "/v1/audit/requests", "rejected_authorization", 403, "not_applicable"
            )
            return ServiceResponse(403, {"error": "auditor role required"}, {})

        rows = self.storage.audit_requests(limit=limit, account_id=account_id)
        body = {
            "requests": [
                {
                    "request_id": row.request_id,
                    "account_id": row.account_id,
                    "timestamp": row.timestamp,
                    "endpoint": row.endpoint,
                    "outcome": row.outcome,
                    "http_status": row.http_status,
                    "rate_limit_status": row.rate_limit_status,
                    "word_count": row.word_count,
                    "decision": row.decision,
                    "green_fraction": row.green_fraction,
                }
                for row in rows
            ]
        }
        if self.response_mode == "binary":
            for row in body["requests"]:
                for field in BINARY_HIDDEN_AUDIT_FIELDS:
                    row.pop(field, None)
        self.storage.log_request(account.account_id, "/v1/audit/requests", "allowed", 200, "not_applicable")
        return ServiceResponse(200, body, {})

    def setup_accounts(self) -> dict[str, str]:
        """Create demonstration accounts if the database is empty."""
        rows = self.storage._connection.execute("SELECT account_id FROM accounts").fetchall()
        if rows:
            raise FileExistsError("accounts already exist; use reset_accounts to recreate them")

        tokens: dict[str, str] = {}
        for account_id, role in (("submitter-01", "submitter"), ("auditor-01", "auditor")):
            token = secrets.token_urlsafe(32)
            self.storage.create_account(account_id, role, token)
            tokens[account_id] = token
        return tokens
