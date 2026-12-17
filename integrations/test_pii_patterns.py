"""One set of personal-data rules for both sides: the AI box keeps a literal copy that must match the shared file."""
import json
from pathlib import Path
import unittest

from app.security import policy_core

SHARED = json.loads(Path(__file__).with_name("pii_patterns.json").read_text(encoding="utf-8"))


class SharedPiiPatternsTest(unittest.TestCase):
    def test_box_rules_match_the_shared_file(self):
        shared = [(rule["name"], rule["pattern"], rule["ignoreCase"]) for rule in SHARED["rules"]]
        self.assertEqual(shared, list(policy_core._MASK_PATTERNS))
        self.assertEqual(SHARED["version"], policy_core.MASKING_VERSION)

    def test_shared_samples(self):
        for sample in SHARED["samples"]:
            with self.subTest(text=sample["text"]):
                decision = policy_core.mask_personal_data(sample["text"])
                self.assertEqual(sorted(sample["types"]), sorted(decision.matched_rules))
                if sample["types"]:
                    self.assertIn(f"[{sample['types'][0]}]", decision.safe_text)

    def test_masked_text_keeps_the_label_and_drops_the_value(self):
        decision = policy_core.mask_personal_data("임대인 김철수가 국민은행 123-456-789012로 받았고 역삼동 123-45번지에 삽니다")
        self.assertEqual("임대인 [NAME]가 국민은행 [ACCOUNT]로 받았고 [ADDRESS]에 삽니다", decision.safe_text)
        self.assertNotIn("김철수", decision.safe_text)

    def test_masking_is_idempotent(self):
        once = policy_core.mask_personal_data("성명: 홍길동, 010-1234-5678").safe_text
        self.assertEqual("성명: [NAME], [PHONE]", once)
        self.assertEqual((), policy_core.mask_personal_data(once).matched_rules)


if __name__ == "__main__":
    unittest.main()
