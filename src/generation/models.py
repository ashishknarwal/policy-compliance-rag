"""Pydantic models for grounded policy generation."""

from typing import Literal

from pydantic import BaseModel, Field

from src.retrieval.models import RetrievedChunk

AbstentionStage = Literal[
    "none",
    "pre_llm_threshold",
    "llm_refusal",
    "post_llm_citation_check",
]


class Citation(BaseModel):
    """A supporting citation tied to a retrieved policy chunk."""

    policy_id: str
    version: str
    page_number: int
    quote: str


class LLMResponseSchema(BaseModel):
    """Strict JSON response schema expected from Ollama."""

    answer: str
    abstained: bool
    abstention_reason: str | None = None
    citations: list[Citation] = Field(default_factory=list)


class LLMGenerationOutput(LLMResponseSchema):
    """Internal generation result with telemetry metadata."""

    abstention_stage: AbstentionStage = "none"
    context_chunks_used: int = 0


class StageTimings(BaseModel):
    """Per-stage latency measurements for one pipeline execution."""

    retrieval_ms: float
    rerank_ms: float
    generation_ms: float
    total_ms: float


class ComplianceAnswer(BaseModel):
    """End-to-end compliance answer with retrieval and generation metadata."""

    query: str
    answer: str
    abstained: bool
    abstention_reason: str | None = None
    abstention_stage: AbstentionStage = "none"
    context_chunks_used: int = 0
    citations: list[Citation]
    top_rerank_score: float | None
    retrieved_chunks: list[RetrievedChunk]
    model_name: str
    timings: StageTimings | None = None
    latency_ms: float
