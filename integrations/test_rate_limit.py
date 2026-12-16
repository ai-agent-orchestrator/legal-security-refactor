from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.dependencies import get_llm_client
from app.main import create_app
from app.security.admission import AdmissionManager
from app.security.budget_store import BudgetStore
from app.security.context import Envelope, RequestContext
from app.security.decisions import SecurityError
from app.security.nemo_adapter import NemoAdapter
from app.security.rate_store import RateStore
from app.security.resource_actions import ResourceActions
from app.services.paid_call_service import PaidCallService


NOTICE = "요청이 많아요. 1분 뒤에 다시 시도해 주세요."


class RateStoreTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.store = RateStore(10, capacity=2, clock=lambda: self.now)

    def test_window_slides_after_60s(self):
        self.assertTrue(self.store.hit("owner"))
        self.now += 30
        for _ in range(9):
            self.assertTrue(self.store.hit("owner"))
        self.now += 29.9
        self.assertFalse(self.store.hit("owner"))
        self.now = 160
        self.assertTrue(self.store.hit("owner"))
        self.assertFalse(self.store.hit("owner"))

    def test_owners_independent(self):
        for _ in range(10):
            self.assertTrue(self.store.hit("owner"))
        self.assertFalse(self.store.hit("owner"))
        self.assertTrue(self.store.hit("other"))

    def test_capacity_exceeded_503(self):
        self.assertTrue(self.store.hit("owner"))
        self.assertTrue(self.store.hit("other"))
        with self.assertRaisesRegex(SecurityError, "RATE_STORE_CAPACITY_EXCEEDED") as caught:
            self.store.hit("third")
        self.assertEqual(caught.exception.status, 503)
        self.now += 60
        self.assertTrue(self.store.hit("third"))


class PaidCallRateTest(unittest.IsolatedAsyncioTestCase):
    async def test_eleventh_call_in_60s_is_429_and_model_not_called(self):
        admission = AdmissionManager(1, 0, 1)
        budget = BudgetStore(Decimal("1"))
        rate = RateStore(10, clock=lambda: 100)
        adapter = NemoAdapter(ResourceActions(admission, budget, rate).registry())
        service = PaidCallService(adapter, admission, budget, Decimal("0.01"), 1)
        model = SimpleNamespace(ask=AsyncMock(return_value="합성 안내"))
        source = Envelope.bind(RequestContext.create("owner", "intake:1", "guidance"), "상담 준비")
        for _ in range(10):
            await service.call(source, model, "안내")
        with self.assertRaisesRegex(SecurityError, "RATE_LIMITED") as caught:
            await service.call(source, model, "안내")
        self.assertEqual(caught.exception.status, 429)
        self.assertEqual(model.ask.await_count, 10)
        self.assertEqual(len(budget.reservations), 10)
        self.assertEqual(admission.active, 0)


class RateResponseTest(unittest.TestCase):
    def test_retry_after_header_and_message(self):
        app = create_app(Settings(_env_file=None, fake_llm=True, guardrail_backend="local"))
        model = SimpleNamespace(model="test", ask=AsyncMock(return_value="합성 안내"))
        app.dependency_overrides[get_llm_client] = lambda: model
        with TestClient(app, headers={"X-Session-ID": "rate-owner"}) as client:
            intake = client.post("/api/intakes", json={
                "clientName": "합성 의뢰인",
                "caseType": "CIVIL",
                "coreStatement": "상담 준비 자료",
            })
            self.assertEqual(intake.status_code, 201)
            path = f'/api/intakes/{intake.json()["intakeId"]}/guidance'
            for _ in range(10):
                self.assertEqual(client.post(path).status_code, 200)
            limited = client.post(path)
            self.assertEqual(limited.status_code, 429)
            self.assertEqual(limited.headers["Retry-After"], "60")
            self.assertEqual(limited.json(), {"code": "RATE_LIMITED", "description": NOTICE})
            self.assertEqual(model.ask.await_count, 10)
