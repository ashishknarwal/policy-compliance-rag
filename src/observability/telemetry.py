"""Structured logging and OpenTelemetry tracing for policy RAG."""

from __future__ import annotations

import json
import logging
import sys
import threading
from typing import TYPE_CHECKING, Any

from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
from opentelemetry import trace
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from src.config import Settings

if TYPE_CHECKING:
    from src.generation.models import ComplianceAnswer

TELEMETRY_LOGGER_NAME = "policy_rag.telemetry"
_JSON_HANDLER_MARKER = "_policy_rag_json_handler"

_lock = threading.RLock()
_tracer_provider: TracerProvider | None = None
_configured_connection_strings: set[str] = set()
_telemetry_logger = logging.getLogger(TELEMETRY_LOGGER_NAME)


def _ensure_json_logger() -> None:
    """Attach one JSON stdout handler to the dedicated telemetry logger."""
    _telemetry_logger.setLevel(logging.INFO)
    _telemetry_logger.propagate = True
    if any(
        getattr(handler, _JSON_HANDLER_MARKER, False)
        for handler in _telemetry_logger.handlers
    ):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    setattr(handler, _JSON_HANDLER_MARKER, True)
    _telemetry_logger.addHandler(handler)


def configure_telemetry(settings: Settings) -> TracerProvider:
    """Configure tracing and structured logging once for the application."""
    global _tracer_provider
    with _lock:
        _ensure_json_logger()

        if _tracer_provider is None:
            resource = Resource.create({SERVICE_NAME: settings.otel_service_name})
            _tracer_provider = TracerProvider(resource=resource)
            trace.set_tracer_provider(_tracer_provider)

        connection_string = (
            settings.applicationinsights_connection_string or ""
        ).strip()
        if (
            connection_string
            and connection_string not in _configured_connection_strings
        ):
            exporter = AzureMonitorTraceExporter(
                connection_string=connection_string
            )
            _tracer_provider.add_span_processor(BatchSpanProcessor(exporter))
            _configured_connection_strings.add(connection_string)

        return _tracer_provider


def get_tracer(name: str = "policy_compliance_rag") -> trace.Tracer:
    """Return a tracer from the configured provider or global OpenTelemetry."""
    if _tracer_provider is not None:
        return _tracer_provider.get_tracer(name)
    return trace.get_tracer(name)


def flush_telemetry(timeout_millis: int = 5000) -> None:
    """Force-flush pending spans, if a flushable provider is configured."""
    provider: Any = _tracer_provider
    if provider is None:
        provider = trace.get_tracer_provider()
    force_flush = getattr(provider, "force_flush", None)
    if callable(force_flush):
        force_flush(timeout_millis)


def log_query_event(answer: ComplianceAnswer) -> None:
    """Emit a single-line structured JSON event for a completed query."""
    _ensure_json_logger()
    timings = answer.timings
    payload: dict[str, Any] = {
        "event": "rag_query",
        "query_length": len(answer.query),
        "abstained": answer.abstained,
        "abstention_stage": answer.abstention_stage,
        "top_rerank_score": answer.top_rerank_score,
        "candidates_retrieved": len(answer.retrieved_chunks),
        "context_chunks_used": answer.context_chunks_used,
        "citations_count": len(answer.citations),
        "cited_policy_ids": [
            citation.policy_id for citation in answer.citations
        ],
        "model_name": answer.model_name,
        "retrieval_ms": timings.retrieval_ms if timings is not None else None,
        "rerank_ms": timings.rerank_ms if timings is not None else None,
        "generation_ms": (
            timings.generation_ms if timings is not None else None
        ),
        "total_ms": timings.total_ms if timings is not None else None,
    }
    _telemetry_logger.info(json.dumps(payload, sort_keys=True))
