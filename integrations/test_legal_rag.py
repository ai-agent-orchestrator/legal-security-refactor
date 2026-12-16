import json
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.security.reference_policy import has_unauthorized_reference
from app.services.legal_rag import collect_evidence, reflect_answer


class LegalRagTests(unittest.TestCase):
    def test_reference_policy_is_applied_without_network(self):
        for reference in ("https://example.com", "127.0.0.1", "[::1]", "records.internal"):
            with self.subTest(reference=reference):
                self.assertTrue(has_unauthorized_reference(f"참조 문서 {reference}"))
        self.assertFalse(has_unauthorized_reference("2026.12.16 계약서를 검토합니다."))

    def test_keyword_rewrite_finds_synthetic_guide_by_case_type(self):
        evidence = collect_evidence("CIVIL", "전세금")
        self.assertTrue(evidence)
        self.assertEqual(evidence[0].guide_id, "G02")
        self.assertEqual(evidence[0].source_version, "synthetic-1")
        self.assertEqual(collect_evidence("CRIMINAL", "전세금"), ())

    def test_reflection_rejects_unretrieved_citations(self):
        evidence = collect_evidence("CIVIL", "전세금")
        self.assertIsNone(reflect_answer("보증금 준비 [G99]", evidence))
        self.assertEqual(reflect_answer("계약서를 준비하세요.", evidence), "계약서를 준비하세요.")
        cited = reflect_answer("계약서를 준비하세요. [G02]", evidence)
        self.assertEqual(cited.count("- [G02]"), 1)
        self.assertNotIn("- [G01]", cited)

    def test_existing_routes_search_without_exposing_raw_personal_data(self):
        app = create_app(Settings(fake_llm=True))
        with TestClient(app) as client:
            ask = AsyncMock(return_value="계약서를 준비하세요. [G02]")
            with patch.object(app.state.llm_client, "ask", ask):
                registered = client.post("/api/intakes", json={
                    "clientName": "합성 의뢰인", "caseType": "CIVIL",
                    "coreStatement": "전세금 문의. 연락처 010-9876-5432.",
                })
                self.assertEqual(registered.status_code, 201)
                intake_id = registered.json()["intakeId"]
                response = client.post(f"/api/intakes/{intake_id}/guidance")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(set(response.json()), {"intakeId", "answer", "model"})
            self.assertIn("검색한 참고자료", response.json()["answer"])
            ask.assert_awaited_once()
            prompt = ask.await_args.args[1]
            self.assertNotIn("010-9876-5432", prompt)
            self.assertEqual(json.loads(prompt)["references"][0]["documentId"], "G02")

    def test_reference_is_blocked_on_existing_intake_route(self):
        app = create_app(Settings(fake_llm=True))
        with TestClient(app) as client:
            response = client.post("/api/intakes", json={
                "clientName": "합성 의뢰인", "caseType": "CIVIL",
                "coreStatement": "계약서 참고 주소 https://example.com",
            })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["blocked"])
        self.assertEqual(response.json()["reasonCode"], "BLOCKED_UNAUTHORIZED_REFERENCE")

    def test_ontology_keeps_only_guides_of_the_mentioned_concept(self):
        # Shares common words with G01, but the facts are about a lease deposit.
        evidence = collect_evidence("CIVIL", "보증금 반환 상담에 필요한 자료를 준비하려고 합니다.")
        self.assertEqual({item.guide_id for item in evidence}, {"G02"})
        self.assertEqual({item.guide_id for item in collect_evidence("CIVIL", "빌려준돈 차용증")}, {"G01"})

    def test_made_up_citation_is_blocked_with_a_reason_code(self):
        app = create_app(Settings(fake_llm=True))
        with TestClient(app) as client:
            with patch.object(app.state.llm_client, "ask", AsyncMock(return_value="준비하세요. [G07]")):
                intake_id = client.post("/api/intakes", json={
                    "clientName": "합성 의뢰인", "caseType": "CIVIL", "coreStatement": "전세금 문의",
                }).json()["intakeId"]
                response = client.post(f"/api/intakes/{intake_id}/guidance")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["blocked"])
        self.assertEqual(response.json()["reasonCode"], "BLOCKED_UNVERIFIED_CITATION")
