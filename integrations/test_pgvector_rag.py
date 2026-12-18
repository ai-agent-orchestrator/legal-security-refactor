import json
import os
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.pgvector_rag import (
    CHUNK_SIZE, DIMENSIONS, Embeddings, PgvectorRepository, chunk_text, vector_parameter,
)


class PgvectorUnitTests(unittest.TestCase):
    def test_chunking_keeps_order_and_bounds(self):
        text = "계약서 첫 문단\n\n" + "가" * (CHUNK_SIZE + 20) + "\n\n마지막 문단"
        chunks = chunk_text(text)
        self.assertEqual(chunks[0], "계약서 첫 문단")
        self.assertEqual(chunks[-1], "마지막 문단")
        self.assertEqual("".join(chunks[1:-1]), "가" * (CHUNK_SIZE + 20))
        self.assertTrue(all(0 < len(chunk) <= CHUNK_SIZE for chunk in chunks))

    def test_embedding_dimension_and_validation(self):
        with patch.dict(os.environ, {"RAG_EMBEDDING_MODEL": "demo-hash-v1"}):
            vector = Embeddings().embed(["전세 보증금"])[0]
        self.assertEqual(len(vector), DIMENSIONS)
        self.assertTrue(vector_parameter(vector).startswith("["))
        for invalid in ([1.0], [0.0] * DIMENSIONS, [float("nan")] * DIMENSIONS):
            with self.assertRaises(ValueError):
                vector_parameter(invalid)

    def test_a_guidance_sends_top_five_chunks_to_llm(self):
        app = create_app(Settings(fake_llm=True))
        rows = [
            {"filename": f"자료 {index}", "content": f"전세 보증금 관련 근거 {index}"}
            for index in range(5)
        ]
        with TestClient(app) as client, patch.dict(os.environ, {"RAG_PGVECTOR_DSN": "test"}):
            with patch("app.services.pgvector_rag.repository_from_env") as repository:
                repository.return_value.search.return_value = rows
                ask = AsyncMock(return_value="계약서를 준비하세요. [G1001]")
                with patch.object(app.state.llm_client, "ask", ask):
                    receipt = client.post("/api/intakes", json={
                        "clientName": "합성 의뢰인", "caseType": "CIVIL",
                        "coreStatement": "전세 보증금 반환 준비",
                    })
                    self.assertEqual(receipt.status_code, 201, receipt.text)
                    reply = client.post(f"/api/intakes/{receipt.json()['intakeId']}/guidance")
                self.assertEqual(reply.status_code, 200, reply.text)
                repository.return_value.search.assert_called_once()
                self.assertEqual(repository.return_value.search.call_args.args[0], "CIVIL")
                references = json.loads(ask.await_args.args[1])["references"]
                self.assertEqual(len(references), 5)
                self.assertIn("전세 보증금 관련 근거 0", references[0]["excerpt"])
                self.assertIn("G1001", reply.json()["answer"])


@unittest.skipUnless(os.environ.get("RAG_TEST_PGVECTOR"), "requires running pgvector database")
class PostgresIntegrationTests(unittest.TestCase):
    def test_upload_and_search_via_real_database(self):
        from app.pgvector_app import app

        category = "SMOKE_" + "".join(chr(65 + int(digit, 16)) for digit in uuid4().hex[:24])
        doc_id = str(uuid4())
        with TestClient(app) as client:
            response = client.post("/api/rag/documents", json={
                "id": doc_id, "filename": "합성임대차.txt", "category": category,
                "text": "보증금 반환 날짜를 임대차 계약서에서 확인한다.\n\n이체 내역을 준비한다.",
            })
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(response.json()["chunkCount"], 2)

        with patch.dict(os.environ, {"RAG_EMBEDDING_MODEL": "demo-hash-v1"}):
            repository = PgvectorRepository(os.environ["RAG_PGVECTOR_DSN"], Embeddings())
        matches = repository.search(category, "보증금 반환 날짜")
        self.assertEqual(len(matches), 2)
        self.assertEqual(str(matches[0]["document_id"]), doc_id)
        self.assertEqual(matches[0]["chunk_index"], 0)
