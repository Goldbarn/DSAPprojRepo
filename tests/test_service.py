"""Tests for the Milestone 2 local detector service."""

import tempfile
import unittest
from pathlib import Path

from wmark.color import generate_key
from wmark.service import DetectorService


class DetectorServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.key_path = root / "watermark.key"
        generate_key(self.key_path)
        self.db_path = root / "service.sqlite3"

    def tearDown(self) -> None:
        self.directory.cleanup()

    def make_service(
        self,
        mode: str = "score",
        rate_limit: bool = True,
        allowance: int = 20,
        threshold: float = 0.55,
        window_seconds: int = 60,
    ) -> DetectorService:
        return DetectorService(
            db_path=self.db_path,
            key_path=self.key_path,
            threshold=threshold,
            response_mode=mode,
            rate_limit_enabled=rate_limit,
            allowance=allowance,
            window_seconds=window_seconds,
            now=lambda: 1000,
        )

    def test_authentication_and_role_authorization(self) -> None:
        service = self.make_service()
        try:
            tokens = service.setup_accounts()
            unknown = service.detect("unknown", "text")
            self.assertEqual(unknown.status, 401)

            submitter = service.detect(tokens["submitter-01"], "text")
            self.assertIn(submitter.status, (200,))

            submitter_audit = service.audit(tokens["submitter-01"])
            self.assertEqual(submitter_audit.status, 403)

            auditor = service.audit(tokens["auditor-01"])
            self.assertEqual(auditor.status, 200)
        finally:
            service.close()

    def test_submitter_cannot_audit_and_auditor_cannot_detect(self) -> None:
        service = self.make_service()
        try:
            tokens = service.setup_accounts()
            self.assertEqual(service.audit(tokens["submitter-01"]).status, 403)
            self.assertEqual(service.detect(tokens["auditor-01"], "text").status, 403)

            rows = service.audit(tokens["auditor-01"]).body["requests"]
            outcomes = {(row["account_id"], row["endpoint"], row["http_status"]) for row in rows}
            self.assertIn(("submitter-01", "/v1/audit/requests", 403), outcomes)
            self.assertIn(("auditor-01", "/v1/detect", 403), outcomes)
        finally:
            service.close()

    def test_binary_response_hides_score_and_counts(self) -> None:
        service = self.make_service(mode="binary")
        try:
            tokens = service.setup_accounts()
            response = service.detect(tokens["submitter-01"], "text text text")
            self.assertEqual(response.status, 200)
            self.assertEqual(set(response.body), {"decision"})

            audit = service.audit(tokens["auditor-01"])
            self.assertEqual(audit.status, 200)
            self.assertTrue(audit.body["requests"])
            for row in audit.body["requests"]:
                for field in ("green_fraction", "green", "total", "distinct", "word_count"):
                    self.assertNotIn(field, row)
        finally:
            service.close()

    def test_score_response_has_fraction_and_decision(self) -> None:
        service = self.make_service(mode="score")
        try:
            tokens = service.setup_accounts()
            response = service.detect(tokens["submitter-01"], "text text text")
            self.assertEqual(response.status, 200)
            self.assertTrue({"green_fraction", "green", "total", "distinct", "decision"} <= set(response.body))
        finally:
            service.close()

    def test_empty_text_is_explicitly_rejected(self) -> None:
        service = self.make_service()
        try:
            tokens = service.setup_accounts()
            response = service.detect(tokens["submitter-01"], "123 -- !!!")
            self.assertEqual(response.status, 422)
            self.assertEqual(response.body, {"error": "input contains no words"})
        finally:
            service.close()

    def test_fixed_window_persists_after_restart(self) -> None:
        service = self.make_service(allowance=2)
        try:
            tokens = service.setup_accounts()
            submitter = tokens["submitter-01"]
            self.assertEqual(service.detect(submitter, "one").status, 200)
            self.assertEqual(service.detect(submitter, "two").status, 200)
            self.assertEqual(service.detect(submitter, "three").status, 429)
        finally:
            service.close()

        service = self.make_service(allowance=2)
        try:
            count = service.storage._connection.execute(
                "SELECT request_count FROM rate_windows WHERE account_id = 'submitter-01'"
            ).fetchone()[0]
            self.assertEqual(count, 2)
            self.assertEqual(service.detect(submitter, "four").status, 429)
        finally:
            service.close()

    def test_rate_limit_can_be_disabled(self) -> None:
        service = self.make_service(rate_limit=False, allowance=1)
        try:
            tokens = service.setup_accounts()
            for word in ("one", "two", "three"):
                response = service.detect(tokens["submitter-01"], word)
                self.assertEqual(response.status, 200)
        finally:
            service.close()

    def test_accounts_have_separate_rate_windows(self) -> None:
        service = self.make_service(allowance=1)
        try:
            tokens = service.setup_accounts()
            first = service.detect(tokens["submitter-01"], "text")
            self.assertEqual(first.status, 200)

            limited = service.detect(tokens["submitter-01"], "text")
            self.assertEqual(limited.status, 429)

            service.storage.create_account("submitter-02", "submitter", "separate-account-token")
            separate = service.detect("separate-account-token", "text")
            self.assertEqual(separate.status, 200)
            self.assertEqual(service.detect("separate-account-token", "text").status, 429)

            counts = dict(service.storage._connection.execute("SELECT account_id, request_count FROM rate_windows"))
            self.assertEqual(counts["submitter-01"], 1)
            self.assertEqual(counts["submitter-02"], 1)
        finally:
            service.close()

    def test_exact_threshold_and_fixed_window_reset(self) -> None:
        service = self.make_service(threshold=0.7, allowance=2, window_seconds=2)
        try:
            tokens = service.setup_accounts()
            submitter = tokens["submitter-01"]
            self.assertEqual(service.detect(submitter, "one").status, 200)
            self.assertEqual(service.detect(submitter, "two").status, 200)
            self.assertEqual(service.detect(submitter, "three").status, 429)

            service.now = lambda: 3000
            self.assertEqual(service.detect(submitter, "four").status, 200)
            self.assertEqual(service.detect(submitter, "five").status, 200)
            self.assertEqual(service.detect(submitter, "six").status, 429)
        finally:
            service.close()


if __name__ == "__main__":
    unittest.main()
