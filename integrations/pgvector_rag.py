"""PostgreSQL retrieval for the public/synthetic training corpus."""

from collections.abc import Sequence
from hashlib import blake2b
import math
import os
import re
from uuid import UUID

from openai import OpenAI, OpenAIError
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

BACKEND_ERRORS = (psycopg.Error, OpenAIError, KeyError, OSError, ValueError)
DIMENSIONS = 1536
TOP_K = 5
CHUNK_SIZE = 420
TOKEN_PATTERN = re.compile(r"[\w]+", re.UNICODE)
NEIGHBORS = """
    SELECT c.id, c.document_id, c.chunk_index, c.content, d.filename,
           c.embedding <=> %s::vector AS distance
      FROM document_chunks AS c
      JOIN documents AS d ON d.id = c.document_id
     WHERE d.category = %s AND d.metadata->>'embeddingModel' = %s
     ORDER BY c.embedding <=> %s::vector
     LIMIT %s
"""


def chunk_text(text: str) -> list[str]:
    chunks = []
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        remaining = " ".join(paragraph.split())
        while len(remaining) > CHUNK_SIZE:
            split_at = remaining.rfind(" ", CHUNK_SIZE // 2, CHUNK_SIZE + 1)
            split_at = CHUNK_SIZE if split_at < 0 else split_at
            chunks.append(remaining[:split_at])
            remaining = remaining[split_at:].lstrip()
        if remaining:
            chunks.append(remaining)
    return chunks


def vector_parameter(values: Sequence[float]) -> str:
    if len(values) != DIMENSIONS or not all(math.isfinite(value) for value in values):
        raise ValueError("Expected a finite 1536-dimensional embedding")
    if not any(values):
        raise ValueError("Cosine search requires a nonzero vector")
    return "[" + ",".join(str(float(value)) for value in values) + "]"


class Embeddings:
    def __init__(self):
        self.model = os.environ.get("RAG_EMBEDDING_MODEL", "demo-hash-v1")
        if self.model not in {"demo-hash-v1", "text-embedding-3-small"}:
            raise ValueError("Unsupported RAG_EMBEDDING_MODEL")

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.model == "demo-hash-v1":
            return [self._demo(text) for text in texts]
        with OpenAI(timeout=15.0, max_retries=0) as client:
            response = client.embeddings.create(
                model=self.model, input=texts, dimensions=DIMENSIONS
            )
        entries = sorted(response.data, key=lambda entry: entry.index)
        if [entry.index for entry in entries] != list(range(len(texts))):
            raise ValueError("Embedding provider returned an invalid batch")
        return [entry.embedding for entry in entries]

    @staticmethod
    def _demo(text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        tokens = TOKEN_PATTERN.findall(text.casefold())
        for token in tokens:
            features = [token, *(token[i:i+3] for i in range(len(token) - 2))]
            for feature in features:
                digest = blake2b(feature.encode(), digest_size=8).digest()
                vector[int.from_bytes(digest) % DIMENSIONS] += 1.0
        if not tokens:
            vector[0] = 1.0
        return vector


class PgvectorRepository:
    def __init__(self, dsn: str, embeddings: Embeddings):
        self.dsn = dsn
        self.embeddings = embeddings

    def save_document(
        self, document_id: UUID, filename: str, category: str, metadata: dict,
        chunks: list[str],
    ) -> int:
        if not chunks:
            raise ValueError("No eligible chunks")
        vectors = self.embeddings.embed(chunks)
        if len(vectors) != len(chunks):
            raise ValueError("Embedding count must match the chunk count")
        records = [
            (document_id, index, content, vector_parameter(vector))
            for index, (content, vector) in enumerate(zip(chunks, vectors, strict=True))
        ]
        properties = {**metadata, "embeddingModel": self.embeddings.model}
        with psycopg.connect(self.dsn, connect_timeout=5) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO documents (id, filename, category, metadata)
                       VALUES (%s, %s, %s, %s)
                       ON CONFLICT (id) DO UPDATE SET filename = EXCLUDED.filename,
                           category = EXCLUDED.category, metadata = EXCLUDED.metadata""",
                    (document_id, filename, category, Jsonb(properties)),
                )
                cursor.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
                cursor.executemany(
                    """INSERT INTO document_chunks (document_id, chunk_index, content, embedding)
                       VALUES (%s, %s, %s, %s::vector)""",
                    records,
                )
        return len(records)

    def search(self, category: str, question: str) -> list[dict]:
        if not question.strip():
            return []
        query_vector = vector_parameter(self.embeddings.embed([question])[0])
        params = (query_vector, category, self.embeddings.model, query_vector, TOP_K)
        with psycopg.connect(self.dsn, connect_timeout=5, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '5s'")
                cursor.execute("SET LOCAL hnsw.iterative_scan = strict_order")
                cursor.execute(NEIGHBORS, params)
                rows = cursor.fetchall()
                if len(rows) < TOP_K:
                    # An approximate scan can miss rows under a category/model filter.
                    cursor.execute("SET LOCAL enable_indexscan = off")
                    cursor.execute(NEIGHBORS, params)
                    rows = cursor.fetchall()
                return rows


def repository_from_env() -> PgvectorRepository:
    return PgvectorRepository(os.environ["RAG_PGVECTOR_DSN"], Embeddings())
