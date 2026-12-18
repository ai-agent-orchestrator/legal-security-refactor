"""Loopback-only FastAPI entry point for the pgvector learning profile."""

import logging
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

from app.main import app
from app.services.legal_rag import safe_excerpt, screen_document
from app.services.pgvector_rag import BACKEND_ERRORS, chunk_text, repository_from_env


class DocumentUpload(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    filename: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=32, pattern=r"^[A-Z_]+$")
    text: str = Field(min_length=1, max_length=24_000)
    source_type: str = Field(default="synthetic", pattern=r"^(synthetic|public)$")


@app.post("/api/rag/documents", status_code=status.HTTP_201_CREATED)
def upload_document(body: DocumentUpload):
    chunks = []
    for chunk in chunk_text(body.text):
        excerpt, reason = screen_document(chunk)
        if not reason and excerpt.strip():
            chunks.append(excerpt)
    if not chunks:
        raise HTTPException(status_code=422, detail="No eligible document chunks")
    try:
        count = repository_from_env().save_document(
            body.id, safe_excerpt(body.filename) or "학습 문서",
            body.category, {"sourceType": body.source_type}, chunks,
        )
    except BACKEND_ERRORS as error:
        # Provider/driver exceptions can include SQL or request text. Do not return or log it.
        logging.getLogger(__name__).warning("RAG upload failed (%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail="RAG storage unavailable") from None
    return {"id": body.id, "chunkCount": count}
