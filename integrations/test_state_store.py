import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.security.budget_store import BudgetStore
from app.security.rate_store import RateStore
from app.security.risk_store import RiskStore
from app.security.state_store import BudgetStoreProtocol, RateStoreProtocol, RiskStoreProtocol, build_stores


class StateStoreTest(unittest.TestCase):
    def test_memory_backend_is_default(self):
        settings = Settings(_env_file=None)
        self.assertEqual(settings.state_backend, "memory")
        with TestClient(create_app(settings)) as client:
            self.assertIsInstance(client.app.state.risk_store, RiskStore)
            self.assertIsInstance(client.app.state.budget_store, BudgetStore)
        self.assertIsInstance(build_stores(settings)[2], RateStore)

    def test_build_stores_types_satisfy_protocols(self):
        risk, budget, rate = build_stores(Settings(_env_file=None))
        self.assertIsInstance(risk, RiskStoreProtocol)
        self.assertIsInstance(budget, BudgetStoreProtocol)
        self.assertIsInstance(rate, RateStoreProtocol)

    def test_redis_backend_without_url_fails_startup(self):
        app = create_app(Settings(_env_file=None, state_backend="redis", redis_url=None))
        with self.assertRaisesRegex(ValueError, "REDIS_URL"):
            with TestClient(app):
                self.fail("redis selection without a URL started")
