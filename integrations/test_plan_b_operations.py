from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from app.security.context import Envelope, RequestContext
from app.security.gateway_classifier import GatewayGrayZoneClassifier
from app.security.operations_audit import OperationsAudit
from app.security.policy_core import mask_personal_data


class PlanBMaskingTest(unittest.TestCase):
    def test_mask_account_card_and_address_without_altering_case_reference_or_amount(self):
        text = ("계좌번호: 123-45-678901 카드번호: 1234-5678-9012-3456 "
                "서울시 강남구 테헤란로12길 34 사건 2026가단12345 청구금 15000000원")
        result = mask_personal_data(text)
        self.assertEqual(result.safe_text, "계좌번호: [ACCOUNT] 카드번호: [CARD] "
                         "[ADDRESS] 사건 2026가단12345 청구금 15000000원")

    def test_mask_contiguous_labeled_numbers_and_reuse_on_outputs(self):
        text = "계좌 번호：１２３４５６７８９０, 카드번호: 1234567890123456."
        masked = mask_personal_data(text).safe_text
        self.assertEqual(masked, "계좌 번호：[ACCOUNT], 카드번호: [CARD].")
        self.assertIsNone(mask_personal_data(masked).safe_text)


class PlanBAuditTest(unittest.TestCase):
    def test_multiple_writers_restart_and_tamper(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "ops.sqlite"
            left, right = OperationsAudit(path), OperationsAudit(path)
            since = datetime.now(timezone.utc)
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(
                    lambda index: (left if index % 2 else right).record("security", reasonCode="WEAK_SIGNAL",
                                                                       text="synthetic confidential text"),
                    range(20),
                ))
            restored = OperationsAudit(path)
            restored.record("budget_balance", remainingUsd="0.05")
            report = restored.summarize(since)
            self.assertEqual(report["counts"]["WEAK_SIGNAL"], 20)
            self.assertEqual(report["budgetRemainingUsd"], "0.05")
            self.assertEqual(restored.verify(), 21)
            with sqlite3.connect(path) as db:
                self.assertNotIn("synthetic confidential text",
                                 str(db.execute("SELECT payload FROM audit").fetchall()))
                db.execute("DELETE FROM audit WHERE id = 3")
            with self.assertRaisesRegex(ValueError, "invalid audit chain"):
                restored.verify()


class PlanBGatewayClassifierTest(unittest.IsolatedAsyncioTestCase):
    async def test_only_exact_model_verdict_can_override_the_rules(self):
        calls = AsyncMock()
        client = object()
        classifier = GatewayGrayZoneClassifier(calls, client)
        masked = Envelope.bind(RequestContext("trace", "session", "snapshot", "guidance"), "[ACCOUNT]")
        for response, expected in ((" attack \n", "attack"), ("benign", "benign"),
                                   ("attack because this is bad", "unknown")):
            calls.call.return_value = response
            self.assertEqual(await classifier.classify_envelope(masked), expected)
        self.assertEqual(calls.call.await_args.args[:2], (masked, client))
        self.assertEqual(calls.call.await_args.kwargs, {"check_rate": False})
