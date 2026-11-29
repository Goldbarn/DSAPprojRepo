"""HTTP-level checks for the local detector service: request parsing and documented status codes."""

import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from service_server import MAX_BODY, make_handler  # noqa: E402

from wmark.color import generate_key  # noqa: E402
from wmark.service import DetectorService  # noqa: E402


class ServiceHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        generate_key(root / "watermark.key")
        self.service = DetectorService(
            db_path=root / "service.sqlite3",
            key_path=root / "watermark.key",
            threshold=0.55,
            response_mode="binary",
        )
        self.tokens = self.service.setup_accounts()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.service))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.service.close()
        self.directory.cleanup()

    def post(self, body: bytes, token: str | None = None, length: int | None = None) -> tuple[int, dict]:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        headers = {"Content-Type": "application/json", "Content-Length": str(len(body) if length is None else length)}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            connection.request("POST", "/v1/detect", body=body, headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def get(self, path: str, token: str) -> tuple[int, dict]:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            connection.request("GET", path, headers={"Authorization": f"Bearer {token}"})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_valid_request_returns_binary_decision(self) -> None:
        status, body = self.post(json.dumps({"passage": "the the the"}).encode(), self.tokens["submitter-01"])
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"decision"})

    def test_invalid_json_returns_400(self) -> None:
        status, body = self.post(b"{not json", self.tokens["submitter-01"])
        self.assertEqual((status, body), (400, {"error": "invalid JSON"}))

    def test_invalid_utf8_returns_400(self) -> None:
        status, _ = self.post(b'{"passage": "\xff"}', self.tokens["submitter-01"])
        self.assertEqual(status, 400)

    def test_wrong_shape_returns_400(self) -> None:
        for body in (b"[]", b'{"passage": 3}', b'{"passage": "a", "extra": 1}', b"{}"):
            with self.subTest(body=body):
                status, _ = self.post(body, self.tokens["submitter-01"])
                self.assertEqual(status, 400)

    def test_empty_body_returns_400(self) -> None:
        status, _ = self.post(b"", self.tokens["submitter-01"])
        self.assertEqual(status, 400)

    def test_oversized_body_returns_413(self) -> None:
        # Declare the size without streaming it: the server rejects on Content-Length before reading,
        # so sending 1 MB races the server closing the socket.
        status, body = self.post(b"", self.tokens["submitter-01"], length=MAX_BODY + 1)
        self.assertEqual((status, body), (413, {"error": "request body is too large"}))

    def test_body_at_limit_is_accepted(self) -> None:
        prefix, suffix = b'{"passage": "', b'"}'
        body = prefix + b"a" * (MAX_BODY - len(prefix) - len(suffix)) + suffix
        status, _ = self.post(body, self.tokens["submitter-01"])
        self.assertEqual(status, 200)

    def test_roles_over_http(self) -> None:
        status, _ = self.post(json.dumps({"passage": "text"}).encode(), self.tokens["auditor-01"])
        self.assertEqual(status, 403)
        status, _ = self.get("/v1/audit/requests", self.tokens["submitter-01"])
        self.assertEqual(status, 403)
        status, _ = self.post(json.dumps({"passage": "text"}).encode(), "unknown-token")
        self.assertEqual(status, 401)

    def test_binary_audit_over_http_has_no_score_fields(self) -> None:
        self.post(json.dumps({"passage": "the the the"}).encode(), self.tokens["submitter-01"])
        status, body = self.get("/v1/audit/requests", self.tokens["auditor-01"])
        self.assertEqual(status, 200)
        self.assertTrue(body["requests"])
        for row in body["requests"]:
            for field in ("green_fraction", "green", "total", "distinct", "word_count"):
                self.assertNotIn(field, row)


if __name__ == "__main__":
    unittest.main()
