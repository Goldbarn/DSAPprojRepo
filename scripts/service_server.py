"""Run the local authenticated detector service and its self-check."""

import argparse
import json
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from wmark.client import ServiceClient
from wmark.color import generate_key
from wmark.service import DetectorService
from wmark.settings import KEY_PATH, RESULTS_DIR, load_settings

MAX_BODY = 1_048_576


def make_handler(service: DetectorService) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status: int, body: dict, headers: dict[str, str] | None = None) -> None:
            payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(payload)

        def bearer_token(self) -> str | None:
            authorization = self.headers.get("Authorization", "")
            if not authorization.startswith("Bearer "):
                return None
            return authorization.removeprefix("Bearer ").strip() or None

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/v1/health":
                return self.reply(
                    200,
                    {"status": "ok", "response_mode": service.response_mode},
                )
            if parsed.path == "/v1/audit/requests":
                query = urllib.parse.parse_qs(parsed.query)
                try:
                    limit = int(query.get("limit", ["100"])[0])
                except ValueError:
                    return self.reply(400, {"error": "limit must be an integer"})
                account_id = query.get("account_id", [None])[0]
                response = service.audit(self.bearer_token(), limit=limit, account_id=account_id)
                return self.reply(response.status, response.body, response.headers)
            self.reply(404, {"error": "not found"})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path != "/v1/detect":
                return self.reply(404, {"error": "not found"})

            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self.reply(400, {"error": "invalid Content-Length"})
            if length <= 0:
                return self.reply(400, {"error": "request body is empty"})
            if length > MAX_BODY:
                return self.reply(413, {"error": "request body is too large"})

            try:
                request_body = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                return self.reply(400, {"error": "invalid JSON"})
            if not isinstance(request_body, dict) or set(request_body) != {"passage"}:
                return self.reply(400, {"error": "body must contain only passage"})
            if not isinstance(request_body["passage"], str):
                return self.reply(400, {"error": "passage must be a string"})

            response = service.detect(self.bearer_token(), request_body["passage"])
            self.reply(response.status, response.body, response.headers)

        def log_message(self, *args: object) -> None:
            pass

    return Handler


def self_check() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        key_path = root / "watermark.key"
        generate_key(key_path)
        db_path = root / "service.sqlite3"

        service = DetectorService(
            db_path=db_path,
            key_path=key_path,
            threshold=0.55,
            response_mode="binary",
            rate_limit_enabled=True,
            allowance=20,
            window_seconds=60,
        )
        try:
            tokens = service.setup_accounts()
            handler = make_handler(service)
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base_url = f"http://127.0.0.1:{server.server_port}"

            submitter = ServiceClient(base_url, tokens["submitter-01"])
            auditor = ServiceClient(base_url, tokens["auditor-01"])

            status, response = submitter.detect("the the the")
            assert status == 200
            assert set(response) == {"decision"}
            assert response["decision"] in ("flagged", "unflagged")

            status, response = auditor.detect("text") if hasattr(auditor, "detect") else (403, {})
            assert status == 403

            status, response = auditor.audit()
            assert status == 200
            assert "requests" in response
            assert all("green_fraction" not in row for row in response["requests"])

            status, response = submitter.detect("")
            assert status == 422

            unknown = ServiceClient(base_url, "unknown")
            status, response = unknown.detect("text")
            assert status == 401

            before_restart = service.storage._connection.execute(
                "SELECT window_start, request_count FROM rate_windows WHERE account_id = 'submitter-01'"
            ).fetchone()
            assert before_restart is not None

            server.shutdown()
            server.server_close()
            service.close()

            service = DetectorService(
                db_path=db_path,
                key_path=key_path,
                threshold=0.55,
                response_mode="binary",
                rate_limit_enabled=True,
                allowance=20,
                window_seconds=60,
            )
            try:
                submitter_count = service.storage._connection.execute(
                    "SELECT request_count FROM rate_windows WHERE account_id = 'submitter-01'"
                ).fetchone()[0]
                assert submitter_count == before_restart[1]
            finally:
                service.close()
        finally:
            if hasattr(service, "storage"):
                service.close()

    print("ok")


def main() -> None:
    parser = argparse.ArgumentParser(prog="service_server", description="Run the local detector service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=RESULTS_DIR / "service" / "state.sqlite3")
    parser.add_argument("--key", type=Path, default=KEY_PATH)
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--response-mode", choices=("score", "binary"), default="score")
    parser.add_argument("--rate-limit", action="store_true")
    parser.add_argument("--allowance", type=int, default=20)
    parser.add_argument("--window-seconds", type=int, default=60)
    parser.add_argument("--setup", action="store_true", help="create demonstration accounts")
    parser.add_argument("--reset", action="store_true", help="reset accounts and state")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()

    if args.self_check:
        return self_check()

    settings = load_settings()
    threshold = args.threshold if args.threshold is not None else settings.threshold
    service = DetectorService(
        db_path=args.db,
        key_path=args.key,
        threshold=threshold,
        response_mode=args.response_mode,
        rate_limit_enabled=args.rate_limit,
        allowance=args.allowance,
        window_seconds=args.window_seconds,
    )

    if args.reset:
        service.storage.reset_accounts()
    if args.setup or args.reset:
        try:
            tokens = service.setup_accounts()
        except FileExistsError as error:
            raise SystemExit(str(error))
        print(json.dumps({"accounts": tokens}, ensure_ascii=False), flush=True)
        return

    handler = make_handler(service)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()


if __name__ == "__main__":
    main()
