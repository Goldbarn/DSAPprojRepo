"""Demonstrate the service controls over HTTP and save the evidence to results/service/.

Shows: an unknown token is rejected (401), each role is denied the other role's endpoint (403),
the 20-per-minute limit rejects the 21st request (429), and the limit still holds after the
service restarts. Uses a throwaway key and database. No tokens or passage text are saved.

Run: uv run python scripts/service_demo.py
"""

import json
import tempfile
import threading
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

from service_server import make_handler

from wmark.client import ServiceClient
from wmark.color import generate_key
from wmark.service import DetectorService
from wmark.settings import RESULTS_DIR, load_settings

OUT = RESULTS_DIR / "service"
ALLOWANCE = 20
WINDOW_SECONDS = 60
PASSAGE = "The old man walked slowly down the quiet road toward the town."


def start(db_path: Path, key_path: Path) -> tuple[DetectorService, ThreadingHTTPServer, str]:
    service = DetectorService(
        db_path=db_path,
        key_path=key_path,
        threshold=load_settings().threshold,
        response_mode="binary",
        rate_limit_enabled=True,
        allowance=ALLOWANCE,
        window_seconds=WINDOW_SECONDS,
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(service))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return service, server, f"http://127.0.0.1:{server.server_port}"


def stop(service: DetectorService, server: ThreadingHTTPServer) -> None:
    server.shutdown()
    server.server_close()
    service.close()


def main() -> None:
    steps: list[dict] = []

    def record(step: str, expected: int, status: int, body: dict) -> None:
        steps.append({"step": step, "expected_status": expected, "status": status, "response": body})
        assert status == expected, f"{step}: expected {expected}, got {status} {body}"

    with tempfile.TemporaryDirectory() as tmp:
        db_path, key_path = Path(tmp) / "state.sqlite3", Path(tmp) / "demo.key"
        generate_key(key_path)
        service, server, url = start(db_path, key_path)
        tokens = service.setup_accounts()
        submitter = ServiceClient(url, tokens["submitter-01"])
        auditor = ServiceClient(url, tokens["auditor-01"])

        record("unknown token calls detect", 401, *ServiceClient(url, "not-a-real-token").detect(PASSAGE))
        record("auditor calls detect", 403, *auditor.detect(PASSAGE))
        record("submitter calls audit", 403, *submitter.audit())
        for n in range(1, ALLOWANCE + 1):
            status, body = submitter.detect(PASSAGE)
            if n in (1, ALLOWANCE):
                record(f"submitter detect request {n} of {ALLOWANCE}", 200, status, body)
        record(f"submitter detect request {ALLOWANCE + 1}", 429, *submitter.detect(PASSAGE))

        stop(service, server)
        service, server, url = start(db_path, key_path)
        submitter = ServiceClient(url, tokens["submitter-01"])
        auditor = ServiceClient(url, tokens["auditor-01"])
        record("submitter detect after service restart", 429, *submitter.detect(PASSAGE))

        status, audit = auditor.audit(limit=200)
        record("auditor reads the request log", 200, status, {"rows": len(audit["requests"])})
        stop(service, server)

    log = audit["requests"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "demo.json").write_text(
        json.dumps(
            {
                "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "response_mode": "binary",
                "rate_limit": {"allowance": ALLOWANCE, "window_seconds": WINDOW_SECONDS},
                "steps": steps,
                "request_log": log,
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    for step in steps:
        print(f"{step['status']}  {step['step']}")
    print(f"saved {OUT / 'demo.json'} ({len(log)} log rows, no tokens or passage text)")


if __name__ == "__main__":
    main()
