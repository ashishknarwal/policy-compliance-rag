"""FastAPI backend for the policy compliance RAG pipeline."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request

from src.api.schemas import HealthResponse, QueryRequest, WarmupResponse
from src.config import Settings
from src.generation.models import ComplianceAnswer
from src.generation.pipeline import ComplianceRAGPipeline
from src.observability.telemetry import configure_telemetry, flush_telemetry

logger = logging.getLogger(__name__)


def get_pipeline(request: Request) -> ComplianceRAGPipeline:
    """Return the application pipeline created during startup."""
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=503,
            detail="Compliance pipeline is not ready.",
        )
    return pipeline


PipelineDependency = Annotated[
    ComplianceRAGPipeline,
    Depends(get_pipeline),
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize shared application resources once on startup."""
    settings = Settings()
    app.state.settings = settings
    configure_telemetry(settings)
    pipeline: ComplianceRAGPipeline | None = None
    try:
        if get_pipeline not in app.dependency_overrides:
            pipeline = ComplianceRAGPipeline(settings)
        app.state.pipeline = pipeline
        yield
    finally:
        current_pipeline = getattr(app.state, "pipeline", None)
        if current_pipeline is not None:
            current_pipeline.close()
        app.state.pipeline = None
        flush_telemetry()


app = FastAPI(
    title="Policy Compliance RAG API",
    version="0.1.0",
    lifespan=lifespan,
)


def _get_settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    if isinstance(settings, Settings):
        return settings
    return Settings()


@app.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Report API configuration and pipeline state without external calls."""
    settings = _get_settings(request)
    pipeline = getattr(request.app.state, "pipeline", None)
    return HealthResponse(
        status="ok",
        index_name=settings.azure_search_index_name,
        model_name=settings.ollama_model_name,
        pipeline_loaded=pipeline is not None,
    )


@app.post("/warmup", response_model=WarmupResponse)
def warmup(
    request: Request,
    pipeline: PipelineDependency,
) -> WarmupResponse:
    """Pre-load the Ollama container and model weights."""
    settings = _get_settings(request)
    started_at = time.perf_counter()
    try:
        ready = bool(pipeline.warmup())
    except (httpx.HTTPError, RuntimeError, OSError) as exc:
        logger.warning("Ollama warmup failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Ollama engine is unreachable or failed to warm up.",
        ) from exc
    latency_ms = (time.perf_counter() - started_at) * 1000.0
    if not ready:
        raise HTTPException(
            status_code=503,
            detail="Ollama engine is unreachable or failed to warm up.",
        )
    return WarmupResponse(
        ready=True,
        model_name=settings.ollama_model_name,
        latency_ms=latency_ms,
    )


@app.post("/query", response_model=ComplianceAnswer)
def query_policy(
    request_body: QueryRequest,
    pipeline: PipelineDependency,
) -> ComplianceAnswer:
    """Run the grounded policy compliance pipeline for a question."""
    try:
        return pipeline.run(
            request_body.query,
            active_only=request_body.active_only,
            policy_id=request_body.policy_id,
        )
    except (httpx.HTTPError, RuntimeError, OSError) as exc:
        logger.warning("Compliance query failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail=(
                "Upstream policy retrieval or generation service failed. "
                "Please try again later."
            ),
        ) from exc
