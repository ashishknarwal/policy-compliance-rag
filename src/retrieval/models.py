"""Pydantic models for retrieval results."""

from pydantic import BaseModel


class RetrievedChunk(BaseModel):
    """A policy chunk returned by hybrid search and optional reranking."""

    id: str
    content: str
    policy_id: str
    version: str
    effective_date: str
    is_active: bool
    page_number: int
    search_score: float
    rerank_score: float | None = None
