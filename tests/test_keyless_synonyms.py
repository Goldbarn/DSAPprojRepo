"""The query attacks' synonym list must share no swap with keyed watermarking."""

import json
import unittest

from wmark.settings import RESULTS_DIR, ROOT
from wmark.text import normalize
from wmark.watermark import load_synonyms


def pairs(synonyms: dict[str, list[str]]) -> set[tuple[str, str]]:
    return {(normalize(word), normalize(candidate)) for word, candidates in synonyms.items() for candidate in candidates}


class KeylessSynonymTests(unittest.TestCase):
    def test_no_pair_overlaps_keyed_list_or_key_forgery_swaps(self) -> None:
        keyed = pairs(load_synonyms(ROOT / "data" / "synonyms.json"))
        for path in (RESULTS_DIR / "attacks" / "key-forgery").glob("*/substitutions.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                keyed.add((normalize(row["old"]), normalize(row["new"])))
        keyless = pairs(load_synonyms(ROOT / "data" / "synonyms_keyless.json"))
        self.assertEqual(keyless & keyed, set())


if __name__ == "__main__":
    unittest.main()
