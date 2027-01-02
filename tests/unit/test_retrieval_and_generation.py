"""Mocked unit tests for retrieval, reranking, and grounded generation."""

from __future__ import annotations

import json
import logging
import math
from typing import Any, Self

import pytest

from src.config import Settings
from src.generation.generator import SAFE_REFUSAL_ANSWER, OllamaComplianceGenerator
from src.generation.models import LLMResponseSchema
from src.generation.prompts import SYSTEM_PROMPT, build_user_prompt
from src.retrieval.models import RetrievedChunk
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.retriever import (
    BGE_QUERY_INSTRUCTION,
    SELECT_FIELDS,
    HybridRetriever,
)


def _make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "azure_storage_account_url": "https://example.blob.core.windows.net/",
        "azure_search_endpoint": "https://example.search.windows.net",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def _make_chunk(
    chunk_id: str,
    *,
    content: str | None = None,
    policy_id: str = "POL-FIN-042",
    version: str = "1.4",
    page_number: int = 1,
    rerank_score: float | None = 0.8,
    search_score: float = 1.0,
) -> RetrievedChunk:
    return RetrievedChunk(
        id=chunk_id,
        content=content if content is not None else f"Content for {chunk_id}",
        policy_id=policy_id,
        version=version,
        effective_date="2026-01-01",
        is_active=True,
        page_number=page_number,
        search_score=search_score,
        rerank_score=rerank_score,
    )


def test_hybrid_retriever_applies_filters_and_prefixes_only_vector_input() -> None:
    settings = _make_settings(embedding_dimensions=4, retrieval_top_k=7)
    encode_calls: list[tuple[str, dict[str, Any]]] = []
    search_calls: list[dict[str, Any]] = []

    class FakeEmbeddingModel:
        def encode(self, text: str, **kwargs: Any) -> list[float]:
            encode_calls.append((text, kwargs))
            return [0.1, 0.2, 0.3, 0.4]

    class FakeSearchClient:
        def search(self, **kwargs: Any) -> list[dict[str, Any]]:
            search_calls.append(kwargs)
            return [
                {
                    "id": "POL-FIN-042_v1-4_p2_c0",
                    "content": "Policy text",
                    "policy_id": "POL-FIN-042",
                    "version": "1.4",
                    "effective_date": "2026-01-01",
                    "is_active": True,
                    "page_number": 2,
                    "@search.score": 2.5,
                }
            ]

    retriever = HybridRetriever(
        settings,
        search_client=FakeSearchClient(),
        embedding_model=FakeEmbeddingModel(),
    )

    results = retriever.retrieve(
        "travel approval limit",
        top_k=7,
        active_only=True,
        policy_id="POL-FIN-042",
    )

    assert len(results) == 1
    assert isinstance(results[0], RetrievedChunk)
    assert results[0].id == "POL-FIN-042_v1-4_p2_c0"
    assert results[0].search_score == 2.5
    assert results[0].rerank_score is None

    assert len(encode_calls) == 1
    encoded_text, encode_kwargs = encode_calls[0]
    assert encoded_text == f"{BGE_QUERY_INSTRUCTION}travel approval limit"
    assert encode_kwargs["normalize_embeddings"] is True
    assert encode_kwargs["show_progress_bar"] is False

    search_call = search_calls[0]
    assert search_call["search_text"] == "travel approval limit"
    assert BGE_QUERY_INSTRUCTION not in search_call["search_text"]
    assert search_call["filter"] == (
        "is_active eq true and policy_id eq 'POL-FIN-042'"
    )
    assert search_call["select"] == list(SELECT_FIELDS)
    assert search_call["top"] == 7
    vector_query = search_call["vector_queries"][0]
    assert list(vector_query.vector) == [0.1, 0.2, 0.3, 0.4]
    assert vector_query.k_nearest_neighbors == 7
    assert vector_query.fields == "content_vector"

    retriever.retrieve("second query")
    assert search_calls[1]["filter"] == "is_active eq true"
    assert search_calls[1]["search_text"] == "second query"

    retriever.retrieve("third query", active_only=False)
    assert search_calls[2]["filter"] is None
    assert search_calls[2]["search_text"] == "third query"

    retriever.retrieve(
        "fourth query",
        active_only=False,
        policy_id="POL-IT-021",
    )
    assert search_calls[3]["filter"] == "policy_id eq 'POL-IT-021'"


def test_cross_encoder_reranker_calibrates_sorts_and_slices() -> None:
    settings = _make_settings(rerank_top_n=2)
    query = "What is the approval limit?"
    chunks = [
        _make_chunk("chunk-1", content="first"),
        _make_chunk("chunk-2", content="second"),
        _make_chunk("chunk-3", content="third"),
        _make_chunk("chunk-4", content="fourth"),
    ]
    raw_logits = [-3.0, 1.5, 0.0, 4.0]

    class FakeCrossEncoder:
        def __init__(self, logits: list[float]) -> None:
            self.logits = logits
            self.calls: list[tuple[list[tuple[str, str]], dict[str, Any]]] = []

        def predict(
            self,
            pairs: list[tuple[str, str]],
            **kwargs: Any,
        ) -> list[float]:
            self.calls.append((pairs, kwargs))
            return self.logits

    model = FakeCrossEncoder(raw_logits)
    reranker = CrossEncoderReranker(settings, model=model)

    ranked = reranker.rerank(query, chunks)

    assert [chunk.id for chunk in ranked] == ["chunk-4", "chunk-2"]
    assert all(
        chunk.rerank_score is not None
        and 0.0 <= chunk.rerank_score <= 1.0
        for chunk in ranked
    )
    assert math.isclose(
        ranked[0].rerank_score or 0.0,
        1.0 / (1.0 + math.exp(-4.0)),
    )
    assert math.isclose(
        ranked[1].rerank_score or 0.0,
        1.0 / (1.0 + math.exp(-1.5)),
    )
    assert (ranked[0].rerank_score or 0.0) > (ranked[1].rerank_score or 0.0)

    assert len(model.calls) == 1
    pairs, predict_kwargs = model.calls[0]
    assert pairs == [(query, chunk.content) for chunk in chunks]
    assert predict_kwargs["activation_fn"]([-1.0, 2.0]) == [-1.0, 2.0]

    empty_model = FakeCrossEncoder([])
    empty_reranker = CrossEncoderReranker(settings, model=empty_model)
    assert empty_reranker.rerank(query, []) == []
    assert empty_model.calls == []


def _stream_lines(
    content: str,
    *,
    done_reason: str = "stop",
    include_done: bool = True,
) -> list[str]:
    pieces = [content[:12], content[12:47], content[47:]]
    lines = [
        "",
        *[
            json.dumps({"message": {"content": piece}, "done": False})
            for piece in pieces
            if piece
        ],
    ]
    if include_done:
        lines.append(
            json.dumps(
                {
                    "message": {"content": ""},
                    "done": True,
                    "done_reason": done_reason,
                }
            )
        )
    return lines


class FakeStreamResponse:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def raise_for_status(self) -> None:
        return None

    def iter_lines(self) -> list[str]:
        return list(self._lines)


class FakeStreamClient:
    def __init__(self, lines: list[str] | None = None) -> None:
        self.lines = lines or []
        self.stream_calls: list[tuple[str, str, dict[str, Any]]] = []

    def stream(
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> FakeStreamResponse:
        self.stream_calls.append((method, url, kwargs))
        return FakeStreamResponse(self.lines)


def _generation_json(
    citations: list[dict[str, Any]],
    *,
    answer: str = "Policy answer [POL-FIN-042 v1.4, p. 1].",
    abstained: bool = False,
) -> str:
    return json.dumps(
        {
            "answer": answer,
            "abstained": abstained,
            "abstention_reason": None if not abstained else "Not covered.",
            "citations": citations,
        }
    )


def _citation(
    *,
    policy_id: str = "POL-FIN-042",
    version: str = "1.4",
    page_number: int = 1,
    quote: str = "Policy answer.",
) -> dict[str, Any]:
    return {
        "policy_id": policy_id,
        "version": version,
        "page_number": page_number,
        "quote": quote,
    }


def test_generator_pre_llm_refusal_skips_http_calls() -> None:
    settings = _make_settings(min_rerank_score=0.35)
    client = FakeStreamClient()
    generator = OllamaComplianceGenerator(settings, client=client)

    low_score_result = generator.generate(
        "question",
        [_make_chunk("low", rerank_score=0.2)],
    )
    empty_result = generator.generate("question", [])

    assert low_score_result.abstained is True
    assert low_score_result.abstention_reason
    assert "below" in low_score_result.abstention_reason.lower()
    assert empty_result.abstained is True
    assert client.stream_calls == []


def test_generator_context_filtering_honors_threshold_and_cap() -> None:
    settings = _make_settings(
        min_rerank_score=0.35,
        context_min_rerank_score=0.50,
        max_context_chunks=2,
    )
    chunks = [
        _make_chunk("A", content="ALPHA", rerank_score=0.90),
        _make_chunk("B", content="BELOW", rerank_score=0.45),
        _make_chunk("C", content="CHARLIE", rerank_score=0.80),
        _make_chunk("D", content="CAP", rerank_score=0.70),
    ]
    client = FakeStreamClient(
        _stream_lines(_generation_json([_citation(quote="ALPHA")]))
    )
    generator = OllamaComplianceGenerator(settings, client=client)

    result = generator.generate("question", chunks)

    assert result.abstained is False
    assert len(client.stream_calls) == 1
    user_prompt = client.stream_calls[0][2]["json"]["messages"][1]["content"]
    assert user_prompt.count("[Source ") == 2
    assert "ALPHA" in user_prompt
    assert "CHARLIE" in user_prompt
    assert "BELOW" not in user_prompt
    assert "CAP" not in user_prompt

    retain_settings = settings.model_copy(
        update={"context_min_rerank_score": 0.95, "max_context_chunks": 3}
    )
    retain_chunks = [
        _make_chunk("TOP", content="TOP", rerank_score=0.90),
        _make_chunk("OTHER", content="OTHER", rerank_score=0.89),
    ]
    retain_client = FakeStreamClient(
        _stream_lines(_generation_json([_citation(quote="TOP")]))
    )
    OllamaComplianceGenerator(
        retain_settings,
        client=retain_client,
    ).generate("question", retain_chunks)
    retained_prompt = retain_client.stream_calls[0][2]["json"]["messages"][1][
        "content"
    ]
    assert retained_prompt.count("[Source ") == 1
    assert "TOP" in retained_prompt
    assert "OTHER" not in retained_prompt


def test_generator_assembles_streamed_ndjson_and_payload() -> None:
    settings = _make_settings()
    chunk = _make_chunk(
        "chunk-1",
        content="Policy text.",
        page_number=3,
        version="1.4",
        rerank_score=0.8,
    )
    content = _generation_json(
        [
            _citation(
                version="1.4",
                page_number=3,
                quote="Policy text.",
            )
        ],
        answer="Answer [POL-FIN-042 v1.4, p. 3].",
    )
    client = FakeStreamClient(_stream_lines(content))
    generator = OllamaComplianceGenerator(settings, client=client)

    result = generator.generate("What is the policy?", [chunk])

    assert result.abstained is False
    assert result.answer == "Answer [POL-FIN-042 v1.4, p. 3]."
    assert len(result.citations) == 1
    assert result.citations[0].page_number == 3

    assert len(client.stream_calls) == 1
    method, url, kwargs = client.stream_calls[0]
    assert method == "POST"
    assert url == "http://localhost:11434/api/chat"
    assert kwargs["timeout"] == settings.ollama_timeout_seconds

    payload = kwargs["json"]
    assert payload["model"] == settings.ollama_model_name
    assert payload["stream"] is True
    assert payload["format"] == LLMResponseSchema.model_json_schema()
    assert set(LLMResponseSchema.model_json_schema()["properties"]) == {
        "answer",
        "abstained",
        "abstention_reason",
        "citations",
    }
    assert payload["options"] == {
        "temperature": 0.0,
        "num_predict": 600,
        "num_ctx": 4096,
    }
    assert payload["messages"][0] == {
        "role": "system",
        "content": SYSTEM_PROMPT,
    }
    assert payload["messages"][1] == {
        "role": "user",
        "content": build_user_prompt("What is the policy?", [chunk]),
    }


def test_generator_raises_truncation_error_for_done_reason_length() -> None:
    settings = _make_settings()
    client = FakeStreamClient(
        _stream_lines('{"answer": "truncated', done_reason="length")
    )
    generator = OllamaComplianceGenerator(settings, client=client)

    with pytest.raises(RuntimeError) as exc_info:
        generator.generate(
            "question",
            [_make_chunk("chunk-1", rerank_score=0.8)],
        )

    assert str(exc_info.value) == (
        "Ollama output truncated at num_predict limit before closing JSON."
    )


def test_generator_normalizes_citations_and_forces_refusal(
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = _make_settings()
    chunk = _make_chunk(
        "chunk-1",
        policy_id="POL-FIN-042",
        version="1.4",
        page_number=5,
        rerank_score=0.8,
    )
    valid_json = _generation_json(
        [
            _citation(
                policy_id=" pol-fin-042 ",
                version="v1.4",
                page_number=5,
                quote="Valid quote.",
            )
        ]
    )
    valid_client = FakeStreamClient(_stream_lines(valid_json))
    valid_result = OllamaComplianceGenerator(
        settings,
        client=valid_client,
    ).generate("question", [chunk])

    assert valid_result.abstained is False
    assert len(valid_result.citations) == 1
    assert valid_result.citations[0].page_number == 5
    assert valid_result.citations[0].quote == "Valid quote."

    invalid_json = _generation_json(
        [
            _citation(
                policy_id="POL-FAKE-999",
                version="v9.9",
                page_number=9,
                quote="Invalid quote.",
            )
        ]
    )
    invalid_client = FakeStreamClient(_stream_lines(invalid_json))
    with caplog.at_level(logging.WARNING):
        refusal = OllamaComplianceGenerator(
            settings,
            client=invalid_client,
        ).generate("question", [chunk])

    assert refusal.abstained is True
    assert refusal.answer == SAFE_REFUSAL_ANSWER
    assert refusal.citations == []
    assert refusal.abstention_reason
    assert any("Dropped" in record.getMessage() for record in caplog.records)
