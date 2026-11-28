"""SQLite-backed account, rate-limit, and request metadata storage."""

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Account:
    account_id: str
    role: str


@dataclass(frozen=True)
class RequestLog:
    request_id: int
    account_id: str
    timestamp: str
    endpoint: str
    outcome: str
    http_status: int
    rate_limit_status: str
    word_count: int | None = None
    decision: str | None = None
    green_fraction: float | None = None


class Storage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self.init_schema()

    def close(self) -> None:
        self._connection.close()

    def init_schema(self) -> None:
        self._connection.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS accounts (
                account_id TEXT PRIMARY KEY,
                role TEXT NOT NULL CHECK (role IN ('submitter', 'auditor')),
                token_hash TEXT NOT NULL UNIQUE,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rate_windows (
                account_id TEXT PRIMARY KEY,
                window_start INTEGER NOT NULL,
                request_count INTEGER NOT NULL,
                FOREIGN KEY (account_id) REFERENCES accounts(account_id)
            );

            CREATE TABLE IF NOT EXISTS request_log (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                outcome TEXT NOT NULL,
                http_status INTEGER NOT NULL,
                rate_limit_status TEXT NOT NULL,
                word_count INTEGER,
                decision TEXT,
                green_fraction REAL
            );
            """
        )
        self._connection.commit()

    @staticmethod
    def token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    def create_account(self, account_id: str, role: str, token: str) -> Account:
        if role not in ("submitter", "auditor"):
            raise ValueError("role must be submitter or auditor")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._connection.execute(
            "INSERT INTO accounts(account_id, role, token_hash, created_at) VALUES (?, ?, ?, ?)",
            (account_id, role, self.token_hash(token), now),
        )
        self._connection.execute(
            "INSERT INTO rate_windows(account_id, window_start, request_count) VALUES (?, 0, 0)",
            (account_id,),
        )
        self._connection.commit()
        return Account(account_id=account_id, role=role)

    def account_for_token(self, token: str) -> Account | None:
        row = self._connection.execute(
            "SELECT account_id, role FROM accounts WHERE token_hash = ? AND enabled = 1",
            (self.token_hash(token),),
        ).fetchone()
        return Account(row["account_id"], row["role"]) if row else None

    def consume_request(self, account_id: str, now: int, allowance: int, window_seconds: int) -> tuple[bool, int, int]:
        """Atomically consume one request in a fixed-window counter."""
        with self._connection:
            row = self._connection.execute(
                "SELECT window_start, request_count FROM rate_windows WHERE account_id = ?",
                (account_id,),
            ).fetchone()
            if row is None:
                raise KeyError(account_id)

            window_start = int(row["window_start"])
            count = int(row["request_count"])
            if window_start == 0 or now - window_start >= window_seconds:
                window_start = now
                count = 0

            if count >= allowance:
                self._connection.execute(
                    "UPDATE rate_windows SET window_start = ?, request_count = ? WHERE account_id = ?",
                    (window_start, count, account_id),
                )
                reset_at = window_start + window_seconds
                return False, allowance - count if count < allowance else 0, reset_at

            count += 1
            self._connection.execute(
                "UPDATE rate_windows SET window_start = ?, request_count = ? WHERE account_id = ?",
                (window_start, count, account_id),
            )
            return True, allowance - count, window_start + window_seconds

    def log_request(
        self,
        account_id: str,
        endpoint: str,
        outcome: str,
        http_status: int,
        rate_limit_status: str,
        word_count: int | None = None,
        decision: str | None = None,
        green_fraction: float | None = None,
    ) -> RequestLog:
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        cursor = self._connection.execute(
            """
            INSERT INTO request_log(
                account_id, timestamp, endpoint, outcome, http_status,
                rate_limit_status, word_count, decision, green_fraction
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                account_id,
                timestamp,
                endpoint,
                outcome,
                http_status,
                rate_limit_status,
                word_count,
                decision,
                green_fraction,
            ),
        )
        self._connection.commit()
        request_id = int(cursor.lastrowid)
        return RequestLog(
            request_id=request_id,
            account_id=account_id,
            timestamp=timestamp,
            endpoint=endpoint,
            outcome=outcome,
            http_status=http_status,
            rate_limit_status=rate_limit_status,
            word_count=word_count,
            decision=decision,
            green_fraction=green_fraction,
        )

    def audit_requests(self, limit: int = 100, account_id: str | None = None) -> list[RequestLog]:
        limit = min(max(limit, 1), 1000)
        if account_id:
            rows = self._connection.execute(
                """
                SELECT request_id, account_id, timestamp, endpoint, outcome, http_status,
                       rate_limit_status, word_count, decision, green_fraction
                FROM request_log WHERE account_id = ? ORDER BY request_id DESC LIMIT ?
                """,
                (account_id, limit),
            ).fetchall()
        else:
            rows = self._connection.execute(
                """
                SELECT request_id, account_id, timestamp, endpoint, outcome, http_status,
                       rate_limit_status, word_count, decision, green_fraction
                FROM request_log ORDER BY request_id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [RequestLog(*row) for row in rows]

    def reset(self) -> None:
        """Reset request counters and metadata, preserving account definitions."""
        with self._connection:
            self._connection.execute("UPDATE rate_windows SET window_start = 0, request_count = 0")
            self._connection.execute("DELETE FROM request_log")

    def reset_accounts(self) -> None:
        """Reset all service state, including account definitions."""
        with self._connection:
            self._connection.execute("DELETE FROM request_log")
            self._connection.execute("DELETE FROM rate_windows")
            self._connection.execute("DELETE FROM accounts")
