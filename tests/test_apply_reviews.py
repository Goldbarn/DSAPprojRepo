"""Tests for reading blind review answers from a review sheet."""

import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from apply_reviews import parse_sheet, quality

FIELDS = ("meaning_preserved", "readable")
SHEET = """# Review

**Reviewer name:**

## 1 of 2 (KF01)

> text

- Meaning preserved: yes
- Readable: No

---

## 2 of 2 (KF02)

> text

- Meaning preserved: Yes
- Readable: {second}

---
"""


class ParseSheetTests(unittest.TestCase):
    def parse(self, second: str) -> dict[str, dict[str, bool]]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review_sheet.md"
            path.write_text(SHEET.format(second=second), encoding="utf-8")
            return parse_sheet(path, FIELDS)

    def test_answers_are_case_insensitive(self) -> None:
        answers = self.parse("Yes")
        self.assertEqual(answers["KF01"], {"meaning_preserved": True, "readable": False})
        self.assertFalse(quality(answers["KF01"]))
        self.assertTrue(quality(answers["KF02"]))

    def test_blank_answer_is_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            self.parse("")

    def test_unfilled_sheet_is_skipped_but_half_filled_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review_sheet.md"
            unfilled = re.sub(r"^(- (?:Meaning preserved|Readable):).*$", r"\1", SHEET.format(second=""), flags=re.M)
            path.write_text(unfilled, encoding="utf-8")
            self.assertEqual(parse_sheet(path, FIELDS), {})
            path.write_text(SHEET.format(second="").replace("Meaning preserved: Yes", "Meaning preserved:"), encoding="utf-8")
            with self.assertRaises(SystemExit):
                parse_sheet(path, FIELDS)

    def test_non_yes_no_answer_is_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            self.parse("maybe")


if __name__ == "__main__":
    unittest.main()
