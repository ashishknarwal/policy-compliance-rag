"""Offline unit tests for telemetry, spans, timings, and stage labels."""

from __future__ import annotations

import json
import logging
from typing import Any, Self

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)

from src.config import Settings
from src.generation.generator import (
    SAFE_REFUSAL_ANSWER,
    OllamaComplianceGenerator,
)
from src.generation.models import (
    Citation,
    ComplianceAnswer,
    LLMGenerationOutput,
    LLMResponseSchema,
    StageTimings,
)
from src.generation.pipeline import ComplianceRAGPipeline
from src.observability import telemetry as telemetry_module
from src.observability.telemetry import (
    TELEMETRY_LOGGER_NAME,
    configure_telemetry,
    log_query_event,
)
from src.retrieval.models import RetrievedChunk


def _make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "azure_storage_account_url": "https://example.blob.core.windows.net/",
        "azure_search_endpoint": "https://example.search.windows.net",
        "applicationinsights_connection_string": None,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def _make_chunk(
    chunk_id: str,
    *,
    content: str = "Policy chunk content.",
    policy_id: str = "POL-FIN-042",
    version: str = "1.4",
    page_number: int = 5,
    rerank_score: float | None = 0.8,
) -> RetrievedChunk:
    return RetrievedChunk(
        id=chunk_id,
        content=content,
        policy_id=policy_id,
        version=version,
        effective_date="2026-01-01",
        is_active=True,
        page_number=page_number,
        search_score=2.0,
        rerank_score=rerank_score,
    )


def test_configure_telemetry_succeeds_without_connection_string(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _make_settings()

    def fail_if_called(**kwargs: Any) -> None:
        raise AssertionError(
            f"AzureMonitorTraceExporter should not be called: {kwargs}"
        )

    monkeypatch.setattr(
        telemetry_module,
        "AzureMonitorTraceExporter",
        fail_if_called,
    )

    provider = configure_telemetry(settings)
    second_provider = configure_telemetry(settings)

    assert isinstance(provider, TracerProvider)
    assert second_provider is provider


def test_pipeline_creates_spans_with_attributes_and_stage_timings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _make_settings()
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(telemetry_module, "_tracer_provider", provider)

    class FakeRetriever:
        def retrieve(
            self,
            query: str,
            *,
            active_only: bool = True,
            policy_id: str | None = None,
        ) -> list[RetrievedChunk]:
            assert query == "What is the policy?"
            assert active_only is True
            assert policy_id is None
            return [
                _make_chunk("chunk-1", rerank_score=None),
                _make_chunk("chunk-2", rerank_score=None),
            ]

    class FakeReranker:
        def rerank(
            self,
            query: str,
            chunks: list[RetrievedChunk],
        ) -> list[RetrievedChunk]:
            assert query == "What is the policy?"
            scores = [0.91, 0.42]
            return [
                chunk.model_copy(update={"rerank_score": score})
                for chunk, score in zip(chunks, scores, strict=True)
            ]

    class FakeGenerator:
        def generate(
            self,
            query: str,
            chunks: list[RetrievedChunk],
        ) -> LLMGenerationOutput:
            assert query == "What is the policy?"
            assert len(chunks) == 2
            return LLMGenerationOutput(
                answer="Policy answer [POL-FIN-042 v1.4, p. 5].",
                abstained=False,
                abstention_reason=None,
                citations=[
                    Citation(
                        policy_id="POL-FIN-042",
                        version="1.4",
                        page_number=5,
                        quote="Policy chunk content.",
                    )
                ],
                abstention_stage="none",
                context_chunks_used=2,
            )

    pipeline = ComplianceRAGPipeline(
        settings,
        retriever=FakeRetriever(),
        reranker=FakeReranker(),
        generator=FakeGenerator(),
    )

    answer = pipeline.run("What is the policy?")

    finished_spans = exporter.get_finished_spans()
    by_name = {span.name: span for span in finished_spans}
    assert set(by_name) == {
        "rag.query",
        "rag.retrieve",
        "rag.rerank",
        "rag.generate",
    }

    root_span = by_name["rag.query"]
    assert root_span.parent is None
    for child_name in ("rag.retrieve", "rag.rerank", "rag.generate"):
        child = by_name[child_name]
        assert child.parent is not None
        assert child.parent.span_id == root_span.context.span_id
        assert child.context.trace_id == root_span.context.trace_id

    root_attributes = root_span.attributes
    assert root_attributes["rag.candidates_count"] == 2
    assert root_attributes["rag.top_rerank_score"] == pytest.approx(0.91)
    assert root_attributes["rag.context_chunks_used"] == 2
    assert root_attributes["rag.abstained"] is False
    assert root_attributes["rag.abstention_stage"] == "none"
    assert root_attributes["rag.citations_count"] == 1
    assert root_attributes["rag.model_name"] == settings.ollama_model_name

    assert by_name["rag.retrieve"].attributes["rag.candidates_count"] == 2
    assert by_name["rag.rerank"].attributes["rag.top_rerank_score"] == (
        pytest.approx(0.91)
    )
    generate_attributes = by_name["rag.generate"].attributes
    assert generate_attributes["rag.context_chunks_used"] == 2
    assert generate_attributes["rag.abstained"] is False
    assert generate_attributes["rag.abstention_stage"] == "none"
    assert generate_attributes["rag.citations_count"] == 1

    timings = answer.timings
    assert isinstance(timings, StageTimings)
    assert timings.retrieval_ms >= 0.0
    assert timings.rerank_ms >= 0.0
    assert timings.generation_ms >= 0.0
    assert timings.total_ms >= timings.retrieval_ms
    assert timings.total_ms >= timings.rerank_ms
    assert timings.total_ms >= timings.generation_ms
    assert answer.abstention_stage == "none"
    assert answer.context_chunks_used == 2
    assert answer.latency_ms == timings.total_ms


class _StreamResponse:
    def __init__(self, content: str) -> None:
        self._lines = [
            json.dumps({"message": {"content": content}, "done": False}),
            json.dumps(
                {
                    "message": {"content": ""},
                    "done": True,
                    "done_reason": "stop",
                }
            ),
        ]

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def raise_for_status(self) -> None:
        return None

    def iter_lines(self) -> list[str]:
        return list(self._lines)


class _StreamClient:
    def __init__(self, content: str) -> None:
        self.content = content
        self.stream_calls = 0

    def stream(self, *args: Any, **kwargs: Any) -> _StreamResponse:
        self.stream_calls += 1
        return _StreamResponse(self.content)


def _llm_response(
    *,
    answer: str,
    abstained: bool,
    abstention_reason: str | None,
    citations: list[dict[str, Any]],
) -> str:
    return json.dumps(
        {
            "answer": answer,
            "abstained": abstained,
            "abstention_reason": abstention_reason,
            "citations": citations,
        }
    )


def _valid_citation() -> dict[str, Any]:
    return {
        "policy_id": "POL-FIN-042",
        "version": "1.4",
        "page_number": 5,
        "quote": "Policy chunk content.",
    }


def test_generator_sets_all_four_abstention_stages() -> None:
    settings = _make_settings(
        min_rerank_score=0.35,
        context_min_rerank_score=0.15,
        max_context_chunks=3,
    )
    chunk = _make_chunk("chunk-1", rerank_score=0.8)

    # none
    none_client = _StreamClient(
        _llm_response(
            answer="Answer [POL-FIN-042 v1.4, p. 5].",
            abstained=False,
            abstention_reason=None,
            citations=[_valid_citation()],
        )
    )
    none_result = OllamaComplianceGenerator(
        settings,
        client=none_client,
    ).generate("question", [chunk])
    assert none_result.abstention_stage == "none"
    assert none_result.abstained is False
    assert none_result.context_chunks_used == 1

    # llm_refusal
    refusal_client = _StreamClient(
        _llm_response(
            answer="I cannot answer this from the policy context.",
            abstained=True,
            abstention_reason="The policy does not cover this request.",
            citations=[],
        )
    )
    refusal_result = OllamaComplianceGenerator(
        settings,
        client=refusal_client,
    ).generate("question", [chunk])
    assert refusal_result.abstention_stage == "llm_refusal"
    assert refusal_result.abstained is True
    assert refusal_result.context_chunks_used == 1

    # post_llm_citation_check
    bad_citation = {
        "policy_id": "POL-FAKE-999",
        "version": "9.9",
        "page_number": 9,
        "quote": "Invalid quote.",
    }
    post_check_client = _StreamClient(
        _llm_response(
            answer="Unsupported answer.",
            abstained=False,
            abstention_reason=None,
            citations=[bad_citation],
        )
    )
    post_check_result = OllamaComplianceGenerator(
        settings,
        client=post_check_client,
    ).generate("question", [chunk])
    assert post_check_result.abstention_stage == "post_llm_citation_check"
    assert post_check_result.abstained is True
    assert post_check_result.answer == SAFE_REFUSAL_ANSWER
    assert post_check_result.citations == []
    assert post_check_result.context_chunks_used == 1

    # pre_llm_threshold
    low_score_client = _StreamClient("{}")
    low_score_result = OllamaComplianceGenerator(
        settings,
        client=low_score_client,
    ).generate("question", [_make_chunk("low", rerank_score=0.2)])
    assert low_score_result.abstention_stage == "pre_llm_threshold"
    assert low_score_result.abstained is True
    assert low_score_result.context_chunks_used == 0
    assert low_score_client.stream_calls == 0


def test_log_query_event_outputs_single_line_json_without_raw_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = _make_settings()
    configure_telemetry(settings)
    raw_query = "raw query secret text that must not be logged"
    raw_chunk_text = "RAW CHUNK TEXT MUST NOT BE LOGGED"
    raw_quote = "RAW QUOTE MUST NOT BE LOGGED"
    answer = ComplianceAnswer(
        query=raw_query,
        answer="Answer with citation [POL-FIN-042 v1.4, p. 5].",
        abstained=False,
        abstention_reason=None,
        abstention_stage="none",
        context_chunks_used=1,
        citations=[
            Citation(
                policy_id="POL-FIN-042",
                version="1.4",
                page_number=5,
                quote=raw_quote,
            )
        ],
        top_rerank_score=0.87,
        retrieved_chunks=[
            _make_chunk(
                "chunk-1",
                content=raw_chunk_text,
                rerank_score=0.87,
            ),
            _make_chunk(
                "chunk-2",
                content="Second chunk text.",
                rerank_score=0.42,
            ),
        ],
        model_name="qwen2.5:7b",
        timings=StageTimings(
            retrieval_ms=1.25,
            rerank_ms=2.5,
            generation_ms=3.75,
            total_ms=8.0,
        ),
        latency_ms=8.0,
    )

    with caplog.at_level(logging.INFO, logger=TELEMETRY_LOGGER_NAME):
        log_query_event(answer)

    records = [
        record
        for record in caplog.records
        if record.name == TELEMETRY_LOGGER_NAME
    ]
    assert records
    message = records[-1].getMessage()
    assert "\n" not in message
    payload = json.loads(message)

    assert payload == {
        "event": "rag_query",
        "query_length": len(raw_query),
        "abstained": False,
        "abstention_stage": "none",
        "top_rerank_score": 0.87,
        "candidates_retrieved": 2,
        "context_chunks_used": 1,
        "citations_count": 1,
        "cited_policy_ids": ["POL-FIN-042"],
        "model_name": "qwen2.5:7b",
        "retrieval_ms": 1.25,
        "rerank_ms": 2.5,
        "generation_ms": 3.75,
        "total_ms": 8.0,
    }
    assert raw_query not in message
    assert raw_chunk_text not in message
    assert raw_quote not in message
    assert set(LLMResponseSchema.model_json_schema()["properties"]) == {
        "answer",
        "abstained",
        "abstention_reason",
        "citations",
    }
