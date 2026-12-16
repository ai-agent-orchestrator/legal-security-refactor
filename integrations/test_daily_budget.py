from datetime import datetime, timedelta, timezone
from decimal import Decimal
import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.security.budget_store import BudgetStore


CENT = Decimal("0.01")
OWNER_LIMIT = Decimal("0.20")
GLOBAL_LIMIT = Decimal("1.00")
BUDGET_MESSAGE = "오늘 AI 안내 사용량을 모두 썼어요. 내일 다시 이용해 주세요."


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 16, 14, 59, 59, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


class DailyBudgetTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.store = BudgetStore(GLOBAL_LIMIT, OWNER_LIMIT, self.clock)

    def charge(self, amount=CENT, owner="member"):
        reservation = self.store.reserve(amount, owner)
        self.assertIsNotNone(reservation)
        self.assertTrue(self.store.settle(reservation, "ESTIMATED"))

    def test_owner_blocked_after_20_fake_calls(self):
        for _ in range(20):
            self.charge()
        self.assertEqual(self.store.spent_today("member"), OWNER_LIMIT)
        self.assertIsNone(self.store.reserve(CENT, "member"))

    def test_other_owner_still_allowed(self):
        self.charge(OWNER_LIMIT)
        self.assertIsNone(self.store.reserve(CENT, "member"))
        self.charge(owner="other")

    def test_global_blocks_at_one_dollar_across_owners(self):
        for index in range(5):
            self.charge(OWNER_LIMIT, str(index))
        self.assertEqual(self.store.spent_today(), GLOBAL_LIMIT)
        self.assertIsNone(self.store.reserve(CENT, "another"))

    def test_resets_at_kst_midnight(self):
        self.charge(OWNER_LIMIT)
        self.assertIsNone(self.store.reserve(CENT, "member"))
        self.clock.now += timedelta(seconds=1)
        self.assertEqual(self.store.spent_today("member"), Decimal(0))
        self.charge(OWNER_LIMIT)

    def test_reservation_settles_to_reserving_day(self):
        reservation = self.store.reserve(OWNER_LIMIT, "member")
        self.assertIsNotNone(reservation)
        self.assertEqual(self.store.spent_today("member"), OWNER_LIMIT)
        self.assertIsNone(self.store.reserve(CENT, "member"))
        self.clock.now += timedelta(seconds=1)
        self.assertTrue(self.store.settle(reservation, "REPORTED", OWNER_LIMIT))
        self.assertEqual(self.store.reservations[reservation].charged, OWNER_LIMIT)
        self.assertEqual(self.store.spent_today(), Decimal(0))
        self.charge(OWNER_LIMIT)
        self.clock.now += timedelta(days=1)
        self.assertFalse(self.store.settle(reservation, "REPORTED", OWNER_LIMIT))
        self.assertEqual(self.store.spent_today(), Decimal(0))

    def test_owner_none_keeps_old_behaviour(self):
        store = BudgetStore(Decimal("0.50"), clock=self.clock)
        reservation = store.reserve(Decimal("0.50"), "member")
        self.assertIsNotNone(reservation)
        self.assertEqual(store.spent, Decimal(0))
        self.assertTrue(store.settle(reservation, "ESTIMATED"))
        self.assertEqual(store.spent, Decimal("0.50"))
        self.assertIsNone(store.reserve(CENT))


class BudgetResponseTest(unittest.TestCase):
    def test_api_returns_budget_message(self):
        # Exercise the daily budget in isolation from the shorter rate window.
        settings = Settings(_env_file=None, fake_llm=True, fake_llm_delay_seconds=0,
                            guardrail_backend="local", request_rate_per_minute=30)
        with TestClient(create_app(settings), headers={"X-Session-ID": "budget-owner"}) as client:
            intake = client.post("/api/intakes", json={
                "clientName": "합성 의뢰인",
                "caseType": "CIVIL",
                "coreStatement": "상담 준비 자료",
            })
            self.assertEqual(intake.status_code, 201)
            path = f'/api/intakes/{intake.json()["intakeId"]}/guidance'
            for _ in range(20):
                response = client.post(path)
                self.assertIn("(가짜 AI 안내)", response.json()["answer"])
            response = client.post(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {
                "blocked": True,
                "reasonCode": "COST_LIMIT_BLOCKED",
                "answer": BUDGET_MESSAGE,
            })


if __name__ == "__main__":
    unittest.main()
