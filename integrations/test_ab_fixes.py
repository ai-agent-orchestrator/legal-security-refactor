"""Fixes from the 2026-12-17 A+B review: owner checks, masking, audit integrity and resource leases."""
import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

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


if __name__ == "__main__":
    unittest.main()
