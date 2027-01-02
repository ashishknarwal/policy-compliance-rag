"""Mocked FastAPI endpoint tests for the compliance API."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import app, get_pipeline
from src.generation.models import Citation, ComplianceAnswer
from src.retrieval.models import RetrievedChunk


class FakePipeline:
    """Pipeline test double that never touches Azure, Ollama, or models."""

    def __init__(self) -> None:
        self.warmup_calls = 0
        self.warmup_result = True
        self.warmup_error: Exception | None = None
        self.run_calls: list[tuple[str, bool, str | None]] = []
        self.query_result: ComplianceAnswer | None = None
        self.query_error: Exception | None = None

    def warmup(self) -> bool:
        self.warmup_calls += 1
        if self.warmup_error is not None:
            raise self.warmup_error
        return self.warmup_result

    def run(
        self,
        query: str,
        *,
        active_only: bool = True,
        policy_id: str | None = None,
    ) -> ComplianceAnswer:
        self.run_calls.append((query, active_only, policy_id))
        if self.query_error is not None:
            raise self.query_error
        if self.query_result is None:
            raise AssertionError("query_result was not configured")
        return self.query_result


def _make_answer(
    *,
    query: str = "What is the daily meal allowance?",
    abstained: bool = False,
    abstention_reason: str | None = None,
) -> ComplianceAnswer:
    citations = (
        []
        if abstained
        else [
            Citation(
                policy_id="POL-FIN-042",
                version="4.0",
                page_number=5,
                quote="Meal allowance is $75 per day.",
            )
        ]
    )
    return ComplianceAnswer(
        query=query,
        answer=(
            "I cannot answer this question from the available policy context."
            if abstained
            else "The daily meal allowance is $75 [POL-FIN-042 v4.0, p. 5]."
        ),
        abstained=abstained,
        abstention_reason=abstention_reason,
        citations=citations,
        top_rerank_score=None if abstained else 0.92,
        retrieved_chunks=[
            RetrievedChunk(
                id="POL-FIN-042_v4-0_p5_c0",
                content="Meal allowance is $75 per day.",
                policy_id="POL-FIN-042",
                version="4.0",
                effective_date="2026-01-01",
                is_active=True,
                page_number=5,
                search_score=3.2,
                rerank_score=None if abstained else 0.92,
            )
        ],
        model_name="qwen2.5:7b",
        latency_ms=12.5,
    )


@pytest.fixture
def fake_pipeline() -> FakePipeline:
    return FakePipeline()


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch,
    fake_pipeline: FakePipeline,
) -> Iterator[TestClient]:
    monkeypatch.setenv(
        "AZURE_STORAGE_ACCOUNT_URL",
        "https://example.blob.core.windows.net/",
    )
    monkeypatch.setenv(
        "AZURE_SEARCH_ENDPOINT",
        "https://example.search.windows.net",
    )
    monkeypatch.setenv("AZURE_SEARCH_INDEX_NAME", "policies-index")
    monkeypatch.setenv("OLLAMA_MODEL_NAME", "qwen2.5:7b")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    app.dependency_overrides[get_pipeline] = lambda: fake_pipeline
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_health_returns_configuration_without_external_calls(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "index_name": "policies-index",
        "model_name": "qwen2.5:7b",
        "pipeline_loaded": False,
    }
    assert fake_pipeline.warmup_calls == 0
    assert fake_pipeline.run_calls == []


def test_warmup_success_returns_ready_and_latency(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    response = client.post("/warmup")

    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is True
    assert body["model_name"] == "qwen2.5:7b"
    assert body["latency_ms"] >= 0.0
    assert fake_pipeline.warmup_calls == 1


def test_warmup_returns_503_when_ollama_is_unreachable(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    fake_pipeline.warmup_result = False

    response = client.post("/warmup")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Ollama engine is unreachable or failed to warm up."
    )


def test_warmup_returns_503_when_warmup_raises(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    fake_pipeline.warmup_error = RuntimeError("connection refused")

    response = client.post("/warmup")

    assert response.status_code == 503
    assert "connection refused" not in response.text
    assert response.json()["detail"]


def test_query_returns_answered_response_and_passes_filters(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    fake_pipeline.query_result = _make_answer()
    payload: dict[str, Any] = {
        "query": "  What is the daily meal allowance?  ",
        "active_only": False,
        "policy_id": "POL-FIN-042",
    }

    response = client.post("/query", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == fake_pipeline.query_result.answer
    assert body["abstained"] is False
    assert body["citations"] == [
        {
            "policy_id": "POL-FIN-042",
            "version": "4.0",
            "page_number": 5,
            "quote": "Meal allowance is $75 per day.",
        }
    ]
    assert fake_pipeline.run_calls == [
        ("What is the daily meal allowance?", False, "POL-FIN-042")
    ]


def test_query_returns_abstained_response(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    fake_pipeline.query_result = _make_answer(
        query="Can I claim pet daycare?",
        abstained=True,
        abstention_reason="No relevant policy context was retrieved.",
    )

    response = client.post(
        "/query",
        json={"query": "Can I claim pet daycare?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["abstained"] is True
    assert body["abstention_reason"] == (
        "No relevant policy context was retrieved."
    )
    assert body["citations"] == []
    assert fake_pipeline.run_calls == [("Can I claim pet daycare?", True, None)]


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "   "},
        {"query": "ab"},
        {"query": "x" * 501},
    ],
)
def test_query_validation_errors_return_422(
    client: TestClient,
    fake_pipeline: FakePipeline,
    payload: dict[str, str],
) -> None:
    response = client.post("/query", json=payload)

    assert response.status_code == 422
    assert fake_pipeline.run_calls == []


def test_query_maps_upstream_failure_without_leaking_details(
    client: TestClient,
    fake_pipeline: FakePipeline,
) -> None:
    fake_pipeline.query_error = RuntimeError(
        "internal stack detail that must not be returned"
    )

    response = client.post(
        "/query",
        json={"query": "What is the daily meal allowance?"},
    )

    assert response.status_code in (502, 503)
    assert response.json()["detail"]
    assert "internal stack detail" not in response.text
    assert fake_pipeline.run_calls == [
        ("What is the daily meal allowance?", True, None)
    ]
