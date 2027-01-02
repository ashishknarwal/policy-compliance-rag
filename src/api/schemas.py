"""Pydantic request and response schemas for the compliance API."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints

QueryText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=500),
]


class QueryRequest(BaseModel):
    """Request payload for a policy compliance question."""

    query: QueryText
    active_only: bool = True
    policy_id: str | None = None


class HealthResponse(BaseModel):
    """Basic API health and configuration information."""

    status: str
    index_name: str
    model_name: str
    pipeline_loaded: bool


class WarmupResponse(BaseModel):
    """Result of pre-loading the local Ollama model."""

    ready: bool
    model_name: str
    latency_ms: float
