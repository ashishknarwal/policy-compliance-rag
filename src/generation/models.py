"""Pydantic models for grounded policy generation."""

from pydantic import BaseModel, Field

from src.retrieval.models import RetrievedChunk


class Citation(BaseModel):
    """A supporting citation tied to a retrieved policy chunk."""

    policy_id: str
    version: str
    page_number: int
    quote: str


class LLMGenerationOutput(BaseModel):
    """Structured response returned by the generation model."""

    answer: str
    abstained: bool
    abstention_reason: str | None = None
    citations: list[Citation] = Field(default_factory=list)


class ComplianceAnswer(BaseModel):
    """End-to-end compliance answer with retrieval and generation metadata."""

    query: str
    answer: str
    abstained: bool
    abstention_reason: str | None = None
    citations: list[Citation]
    top_rerank_score: float | None
    retrieved_chunks: list[RetrievedChunk]
    model_name: str
    latency_ms: float
