from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import asyncio
import os
import time
import sys
import unittest
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.security.budget_store import BudgetStore
from app.security.decisions import SecurityError
from app.security.rate_store import RateStore
from app.security.risk_store import RiskStore
from app.security.state_store import build_stores


TEST_URL = os.environ.get("REDIS_TEST_URL")
REQUIRE_REDIS = bool(os.environ.get("REDIS_TEST_REQUIRED") or TEST_URL)


def load_tests(loader, tests, pattern):
    if not REQUIRE_REDIS:
        # The ordinary build exercises the memory backend without a Redis service.
        return unittest.TestSuite()
    return tests


class RedisStateTest(unittest.TestCase):
    def setUp(self):
        if not TEST_URL:
            raise RuntimeError("REDIS_TEST_URL is required for the Redis CI step")
        from app.security.redis_stores import connect_redis

        # Each case gets its own database on the disposable CI server.
        cases = sorted(name for name in dir(type(self)) if name.startswith("test_"))
        database = 1 + cases.index(self._testMethodName)
        url = urlsplit(TEST_URL)._replace(path=f"/{database}").geturl()
        self.client = connect_redis(url)
        self.addCleanup(self.client.close)
        self.client.ping()
        self.now = datetime(2026, 12, 16, 14, 59, 59, tzinfo=timezone.utc)
        self.seconds = 100.0

    def redis_budget(self):
        from app.security.redis_stores import RedisBudgetStore

        return RedisBudgetStore(self.client, Decimal("1"), Decimal("0.20"), lambda: self.now)

    def test_budget_same_rules_as_memory(self):
        stores = (BudgetStore(Decimal("1"), Decimal("0.20"), lambda: self.now), self.redis_budget())
        for store in stores:
            for owner in range(5):
                reservation = store.reserve(Decimal("0.20"), f"owner{owner}")
                self.assertIsNotNone(reservation)
                self.assertIsNone(store.reserve(Decimal("0.01"), f"owner{owner}"))
                self.assertTrue(store.settle(reservation, "ESTIMATED"))
                self.assertFalse(store.settle(reservation, "ESTIMATED"))
            self.assertIsNone(store.reserve(Decimal("0.01"), "sixth"))
            self.assertEqual(store.spent_today(), Decimal("1"))
        self.now += timedelta(seconds=1)
        open_reservations = []
        for store in stores:
            self.assertEqual(store.spent_today(), Decimal(0))
            reserve = store.reserve(Decimal("0.20"), "owner0")
            self.assertIsNotNone(reserve)
            open_reservations.append(reserve)
        self.now += timedelta(days=1)
        for store, reserve in zip(stores, open_reservations, strict=True):
            self.assertTrue(store.settle(reserve, "REPORTED", Decimal("0.20")))
            self.assertEqual(store.spent_today(), Decimal(0))

    def test_rate_same_rules_as_memory(self):
        from app.security.redis_stores import RedisRateStore

        stores = (RateStore(2, 2, lambda: self.seconds),
                  RedisRateStore(self.client, 2, 2, lambda: self.seconds))
        for store in stores:
            self.assertTrue(store.hit("owner"))
            self.assertTrue(store.hit("owner"))
            self.assertFalse(store.hit("owner"))
            self.assertTrue(store.hit("other"))
            with self.assertRaisesRegex(SecurityError, "RATE_STORE_CAPACITY_EXCEEDED"):
                store.hit("third")
        self.seconds += 60
        for store in stores:
            self.assertTrue(store.hit("third"))

    def test_risk_lock_same_as_memory(self):
        from app.security.redis_stores import RedisRiskStore

        for store in (RiskStore(900, 1, 2), RedisRiskStore(self.client, 900, 1, 2)):
            self.assertFalse(store.blocked("owner"))
            self.assertTrue(store.record("owner", "a", "input", "TEST"))
            self.assertFalse(store.record("owner", "a", "input", "TEST"))
            self.assertTrue(store.record("owner", "b", "input", "TEST"))
            self.assertTrue(store.blocked("owner"))
            self.assertFalse(store.record("owner", "c", "input", "TEST"))
            with self.assertRaisesRegex(SecurityError, "RISK_STORE_CAPACITY_EXCEEDED"):
                store.record("other", "d", "input", "TEST")

    def test_abandoned_reservation_keeps_its_charge_and_is_counted(self):
        from app.security.redis_stores import OPEN_RESERVATIONS, RedisBudgetStore

        store = RedisBudgetStore(self.client, Decimal("1"), None, lambda: self.now, deadline_ms=1)
        settled = store.reserve(Decimal("0.10"))
        self.assertTrue(store.settle(settled, "RELEASED"))
        self.assertIsNone(self.client.zscore(OPEN_RESERVATIONS, settled))
        stale = store.reserve(Decimal("0.30"))
        time.sleep(0.02)
        self.assertIsNotNone(store.reserve(Decimal("0.01")))
        self.assertEqual(store.abandoned_today(), 1)
        self.assertEqual(self.client.hget(f"legal:v1:budget:reservation:{stale}", "state"), b"ABANDONED")
        self.assertFalse(store.settle(stale, "RELEASED"))
        self.assertEqual(store.spent_today(), Decimal("0.31"))

    def test_concurrent_reserve_never_exceeds_limit(self):
        with ThreadPoolExecutor(max_workers=12) as pool:
            reservations = list(pool.map(
                lambda n: self.redis_budget().reserve(Decimal("0.05"), f"owner{n}"), range(50)))
        self.assertEqual(sum(key is not None for key in reservations), 20)

    def test_redis_down_returns_503_and_spring_fallback_path(self):
        settings = Settings(_env_file=None, state_backend="redis", redis_url="redis://127.0.0.1:1",
                            fake_llm=True, guardrail_backend="local")
        risk, budget, rate = build_stores(settings)
        for operation in (lambda: risk.blocked("owner"), lambda: budget.reserve(Decimal("0.01"), "owner"),
                          lambda: rate.hit("owner")):
            with self.assertRaisesRegex(SecurityError, "STATE_STORE_UNAVAILABLE") as caught:
                operation()
            self.assertEqual(caught.exception.status, 503)
        with TestClient(create_app(settings)) as client:
            response = client.post("/api/intakes", json={"clientName": "합성", "caseType": "CIVIL",
                                                          "coreStatement": "상담 준비 자료"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["code"], "STATE_STORE_UNAVAILABLE")

    def test_keys_have_ttl(self):
        from app.security.redis_stores import RedisRateStore, RedisRiskStore

        self.redis_budget().reserve(Decimal("0.01"), "owner")
        RedisRateStore(self.client, 10).hit("owner")
        RedisRiskStore(self.client, 900, 1000, 3).record("owner", "a", "input", "TEST")
        for kind, maximum in (("budget", 172800), ("rate", 120), ("risk", 900)):
            keys = list(self.client.scan_iter(match=f"legal:v1:{kind}:*"))
            self.assertTrue(keys)
            for key in keys:
                self.assertLessEqual(1, self.client.ttl(key))
                self.assertLessEqual(self.client.ttl(key), maximum)


class RedisAdmissionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from redis.asyncio import Redis
        from app.security.redis_admission import RedisAdmissionManager

        url = urlsplit(TEST_URL)._replace(path="/15").geturl()
        namespace = "legal:test:admission:" + uuid4().hex
        self.clients = [Redis.from_url(url, socket_timeout=0.25) for _ in range(2)]
        for client in self.clients:
            self.addAsyncCleanup(client.aclose)
        self.managers = [RedisAdmissionManager(client, 4, 8, 1, 0.4, namespace=namespace)
                         for client in self.clients]

    async def test_twelve_requests_share_four_slots_across_workers(self):
        active = high_water = 0
        entered = asyncio.Event()
        release = asyncio.Event()

        async def call(manager):
            nonlocal active, high_water
            async with manager.lease():
                active += 1
                high_water = max(high_water, active)
                if active == 4:
                    entered.set()
                try:
                    await release.wait()
                finally:
                    active -= 1

        pending = asyncio.gather(*(call(self.managers[number % 2]) for number in range(12)))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            await asyncio.sleep(0.1)
            self.assertEqual(high_water, 4)
            release.set()
            await pending
            self.assertEqual(high_water, 4)
        finally:
            release.set()
            if not pending.done():
                await pending

    async def test_no_wait_lease_fails_at_once_when_slots_are_full(self):
        from app.security.decisions import SecurityError

        first, second = self.managers
        holders = [first.lease() for _ in range(4)]
        for holder in holders:
            await holder.__aenter__()
        try:
            started = asyncio.get_running_loop().time()
            with self.assertRaises(SecurityError) as error:
                async with second.lease(wait=False):
                    self.fail("a full set of slots must not be passed")
            self.assertEqual(error.exception.code, "GENERATION_CAPACITY_EXCEEDED")
            self.assertLess(asyncio.get_running_loop().time() - started, 0.3)
            self.assertEqual(await self.clients[1].zcard(first._keys[1]), 0)
        finally:
            for holder in holders:
                await holder.__aexit__(None, None, None)
        async with second.lease(wait=False):
            self.assertEqual(second.active, 1)

    async def test_heartbeat_keeps_a_long_call_in_its_slot(self):
        from app.security.decisions import SecurityError
        from app.security.redis_admission import RedisAdmissionManager

        namespace = "legal:test:heartbeat:" + uuid4().hex
        first, second = (RedisAdmissionManager(client, 1, 1, 1, 0.4, namespace=namespace)
                         for client in self.clients)
        first._active_ms = second._active_ms = 300
        async with first.lease():
            await asyncio.sleep(0.9)
            self.assertIsNotNone(await self.clients[1].zscore(first._keys[0], next(iter(
                await self.clients[1].zrange(first._keys[0], 0, -1)))))
            with self.assertRaises(SecurityError):
                async with second.lease(wait=False):
                    self.fail("a live call lost its slot")
        async with second.lease(wait=False):
            self.assertEqual(second.active, 1)

    async def test_cancelled_lease_releases_its_slot(self):
        first, second = self.managers
        started = asyncio.Event()

        async def take_slot():
            async with first.lease():
                started.set()
                await asyncio.Future()

        task = asyncio.create_task(take_slot())
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(await self.clients[1].zcard(first._keys[0]), 0)
        async with second.lease():
            self.assertEqual(second.active, 1)


# Spawn whole interpreters so an in-process semaphore cannot satisfy this check.
_ADMISSION_WORKER = """
import asyncio
import os
import sys
from urllib.parse import urlsplit
from redis.asyncio import Redis
from app.security.redis_admission import RedisAdmissionManager

async def run():
    namespace = sys.argv[1]
    url = urlsplit(os.environ["REDIS_TEST_URL"])._replace(path="/15").geturl()
    async with Redis.from_url(url, socket_timeout=0.25) as client:
        manager = RedisAdmissionManager(client, 4, 8, 4, 1, namespace=namespace)
        await client.incr(namespace + ":ready")
        async with asyncio.timeout(5):
            while not await client.exists(namespace + ":go"):
                await asyncio.sleep(0.01)

        async def request():
            async with manager.lease():
                await client.eval(
                    "local n = redis.call('INCR', KEYS[1]); "
                    "local max = tonumber(redis.call('GET', KEYS[2]) or '0'); "
                    "if n > max then redis.call('SET', KEYS[2], n) end; return n",
                    2, namespace + ":executing", namespace + ":peak",
                )
                try:
                    await asyncio.sleep(0.18)
                finally:
                    await client.decr(namespace + ":executing")
                await client.incr(namespace + ":done")

        await asyncio.gather(*(request() for _ in range(6)))

asyncio.run(run())
"""


class RedisCrossProcessAdmissionTest(unittest.IsolatedAsyncioTestCase):
    async def test_two_processes_share_the_same_generation_limit(self):
        from redis.asyncio import Redis

        namespace = "legal:test:process:" + uuid4().hex
        url = urlsplit(TEST_URL)._replace(path="/15").geturl()
        children = []
        async with Redis.from_url(url, socket_timeout=0.25) as client:
            try:
                for _ in range(2):
                    children.append(await asyncio.create_subprocess_exec(
                        sys.executable, "-c", _ADMISSION_WORKER, namespace,
                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                    ))
                async with asyncio.timeout(8):
                    while int(await client.get(namespace + ":ready") or 0) != 2:
                        await asyncio.sleep(0.02)
                await client.set(namespace + ":go", "1")
                results = await asyncio.wait_for(
                    asyncio.gather(*(child.communicate() for child in children)), 15,
                )
                for child, (_, errors) in zip(children, results, strict=True):
                    self.assertEqual(child.returncode, 0, errors.decode("utf-8", errors="replace"))
                self.assertEqual(int(await client.get(namespace + ":done")), 12)
                self.assertEqual(int(await client.get(namespace + ":peak")), 4)
                self.assertEqual(int(await client.get(namespace + ":executing")), 0)
                self.assertEqual(await client.zcard(namespace + ":active"), 0)
                self.assertEqual(await client.zcard(namespace + ":waiting"), 0)
            finally:
                for child in children:
                    if child.returncode is None:
                        child.kill()
                        await child.wait()
                keys = [name async for name in client.scan_iter(match=namespace + ":*")]
                if keys:
                    await client.delete(*keys)
