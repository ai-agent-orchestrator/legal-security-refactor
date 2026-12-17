"""Fixes from the 2026-12-17 A+B review: owner checks, masking, audit integrity and resource leases."""
import asyncio
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import IdempotencyConflictError
from app.main import create_app
from app.services.guidance_replays import GuidanceReplays
from app.services.guidance_service import GuidanceService

INTAKE = {"clientName": "합성 의뢰인", "caseType": "CIVIL", "coreStatement": "합성 보증금 반환 문의",
          "desiredNextStep": "상담"}


class SessionRequiredTest(unittest.TestCase):
    def test_deployed_box_refuses_intake_calls_without_session(self):
        with TestClient(create_app(Settings(fake_llm=True, require_session_id=True))) as client:
            refused = client.post("/api/intakes", json=INTAKE)
            self.assertEqual(refused.status_code, 400)
            self.assertEqual(refused.json()["code"], "SESSION_REQUIRED")
            created = client.post("/api/intakes", json=INTAKE, headers={"X-Session-ID": "owner-a"})
            self.assertEqual(created.status_code, 201)
            intake_id = created.json()["intakeId"]
            self.assertEqual(client.get(f"/api/intakes/{intake_id}").status_code, 400)
            self.assertEqual(client.get(f"/api/intakes/{intake_id}",
                                        headers={"X-Session-ID": "owner-b"}).status_code, 404)
            self.assertEqual(client.get(f"/api/intakes/{intake_id}",
                                        headers={"X-Session-ID": "owner-a"}).status_code, 200)

    def test_lab_default_keeps_anonymous_intakes(self):
        with TestClient(create_app(Settings(fake_llm=True))) as client:
            self.assertEqual(client.post("/api/intakes", json=INTAKE).status_code, 201)


GUIDE = {"caseType": "CIVIL", "coreStatement": "합성 보증금 반환 문의", "desiredNextStep": "상담"}


class StatelessGuidanceTest(unittest.TestCase):
    def deployed(self):
        return TestClient(create_app(Settings(fake_llm=True, require_session_id=True, intake_store_enabled=False)))

    def test_guidance_answers_and_keeps_nothing(self):
        with self.deployed() as client:
            refused = client.post("/api/guidance", json=GUIDE)
            self.assertEqual(refused.status_code, 400)
            self.assertEqual(refused.json()["code"], "SESSION_REQUIRED")
            answered = client.post("/api/guidance", json=GUIDE, headers={"X-Session-ID": "owner-a"})
            self.assertEqual(answered.status_code, 200, answered.text)
            self.assertIn("(가짜 AI 안내)", answered.json()["answer"])
            self.assertEqual(client.app.state.intake_repository._items, {})
            store = client.post("/api/intakes", json=INTAKE, headers={"X-Session-ID": "owner-a"})
            self.assertEqual(store.status_code, 404)
            self.assertEqual(store.json()["code"], "INTAKE_STORE_DISABLED")
            self.assertEqual(client.get("/api/intakes/1", headers={"X-Session-ID": "owner-a"}).status_code, 404)

    def test_blocked_request_is_answered_without_a_record(self):
        with self.deployed() as client:
            blocked = client.post("/api/guidance", headers={"X-Session-ID": "owner-a"},
                                  json=dict(GUIDE, coreStatement="참고 주소 https://example.com"))
            self.assertEqual(blocked.status_code, 200)
            self.assertTrue(blocked.json()["blocked"])

    def test_repeated_key_returns_the_first_answer_without_a_second_call(self):
        original = GuidanceService.guide
        with self.deployed() as client, mock.patch.object(GuidanceService, "guide", autospec=True,
                                                          side_effect=original) as calls:
            headers = {"X-Session-ID": "owner-a", "Idempotency-Key": "submit-0001"}
            first = client.post("/api/guidance", json=GUIDE, headers=headers)
            second = client.post("/api/guidance", json=GUIDE, headers=headers)
            self.assertEqual(first.json(), second.json())
            self.assertEqual(calls.call_count, 1)
            reused = client.post("/api/guidance", json=dict(GUIDE, coreStatement="다른 문의"), headers=headers)
            self.assertEqual(reused.status_code, 409)
            self.assertEqual(reused.json()["code"], "IDEMPOTENCY_KEY_REUSED")
            other = client.post("/api/guidance", json=GUIDE,
                                headers={"X-Session-ID": "owner-b", "Idempotency-Key": "submit-0001"})
            self.assertEqual(other.status_code, 200)
            self.assertEqual(calls.call_count, 2)


class BridgeTokenRotationTest(unittest.TestCase):
    CURRENT = "c" * 32
    UPCOMING = "n" * 32

    def test_current_and_next_tokens_pass_and_others_do_not(self):
        settings = Settings(fake_llm=True, legal_split_bridge_token=self.CURRENT,
                            legal_split_bridge_token_next=self.UPCOMING)
        with TestClient(create_app(settings)) as client:
            for token, refused in ((self.CURRENT, False), (self.UPCOMING, False), ("x" * 32, True), ("", True)):
                with self.subTest(token=token[:1]):
                    headers = {"X-Legal-Bridge-Token": token} if token else {}
                    status = client.get("/api/intakes", headers=headers).status_code
                    self.assertEqual(refused, status == 403, status)

    def test_next_token_alone_or_short_is_refused_at_start(self):
        for settings in (Settings(fake_llm=True, legal_split_bridge_token_next=self.UPCOMING),
                         Settings(fake_llm=True, legal_split_bridge_token=self.CURRENT,
                                  legal_split_bridge_token_next="short")):
            with self.assertRaisesRegex(ValueError, "LEGAL_SPLIT_BRIDGE_TOKEN_NEXT"):
                with TestClient(create_app(settings)):
                    pass


class GuidanceReplaysTest(unittest.TestCase):
    def test_concurrent_calls_share_one_run(self):
        replays, runs = GuidanceReplays(), []

        async def work():
            runs.append(1)
            await asyncio.sleep(0.05)
            return 200, {"answer": "ok"}

        async def both():
            return await asyncio.gather(replays.run("s", "key-0001", "h", work),
                                        replays.run("s", "key-0001", "h", work))

        self.assertEqual(asyncio.run(both()), [(200, {"answer": "ok"})] * 2)
        self.assertEqual(len(runs), 1)

    def test_failure_is_not_kept_and_entries_expire_and_stay_bounded(self):
        now = [0.0]
        replays = GuidanceReplays(ttl_seconds=10, max_entries=2, clock=lambda: now[0])

        async def fail():
            raise RuntimeError("model down")

        async def ok():
            return 200, {}

        async def scenario():
            with self.assertRaises(RuntimeError):
                await replays.run("s", "key-0001", "h", fail)
            self.assertEqual(await replays.run("s", "key-0001", "h", ok), (200, {}))
            with self.assertRaises(IdempotencyConflictError):
                await replays.run("s", "key-0001", "other", ok)
            for index in range(3):
                await replays.run("s", f"key-100{index}", "h", ok)
            self.assertEqual(len(replays), 2)
            now[0] = 11
            await replays.run("s", "key-2000", "h", ok)
            self.assertEqual(len(replays), 1)

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
