"""Grounded policy generation with Ollama and citation guardrails."""

from __future__ import annotations

import json
import logging
from types import TracebackType
from typing import Any, NoReturn, Self

import httpx
from pydantic import ValidationError

from src.config import Settings
from src.generation.models import LLMGenerationOutput, LLMResponseSchema
from src.generation.prompts import SYSTEM_PROMPT, build_user_prompt
from src.retrieval.models import RetrievedChunk

SAFE_REFUSAL_ANSWER = (
    "I cannot answer this question based on the available policy context."
)
WARMUP_KEEP_ALIVE = "5m"

logger = logging.getLogger(__name__)


class OllamaComplianceGenerator:
    """Generate grounded answers with pre-LLM and post-LLM guardrails."""

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self._owns_client = client is None
        self._client = client if client is not None else httpx.Client()

    def generate(
        self,
        query: str,
        chunks: list[RetrievedChunk],
    ) -> LLMGenerationOutput:
        """Generate and validate an answer from the supplied policy chunks."""
        pre_llm_refusal = self._pre_llm_refusal(chunks)
        if pre_llm_refusal is not None:
            return pre_llm_refusal

        context_chunks = self._select_context_chunks(chunks)
        payload = {
            "model": self.settings.ollama_model_name,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": build_user_prompt(query, context_chunks),
                },
            ],
            "stream": True,
            "format": LLMResponseSchema.model_json_schema(),
            "options": {
                "temperature": 0.0,
                "num_predict": 600,
                "num_ctx": 4096,
            },
        }
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
        combined_content = self._stream_chat(url, payload)
        parsed_output = self._parse_generation_output(combined_content)
        output = LLMGenerationOutput(
            answer=parsed_output.answer,
            abstained=parsed_output.abstained,
            abstention_reason=parsed_output.abstention_reason,
            citations=parsed_output.citations,
            context_chunks_used=len(context_chunks),
        )
        return self._verify_citations(output, context_chunks)

    def warmup(self) -> bool:
        """Send a lightweight keep-alive request to pre-load the model."""
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/generate"
        payload = {
            "model": self.settings.ollama_model_name,
            "prompt": "",
            "stream": False,
            "keep_alive": WARMUP_KEEP_ALIVE,
        }
        try:
            response = self._client.post(
                url,
                json=payload,
                timeout=self.settings.ollama_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.HTTPError:
            return False
        return True

    def close(self) -> None:
        """Close the HTTP client when owned by this generator."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _pre_llm_refusal(
        self,
        chunks: list[RetrievedChunk],
    ) -> LLMGenerationOutput | None:
        if not chunks:
            return LLMGenerationOutput(
                answer=(
                    "I cannot answer this question because no relevant policy "
                    "context was retrieved."
                ),
                abstained=True,
                abstention_reason="No relevant policy chunks were retrieved.",
                citations=[],
                abstention_stage="pre_llm_threshold",
                context_chunks_used=0,
            )

        scores = [
            chunk.rerank_score
            for chunk in chunks
            if chunk.rerank_score is not None
        ]
        top_score = max(scores) if scores else None
        if top_score is None or top_score < self.settings.min_rerank_score:
            if top_score is None:
                reason = "No rerank scores were available for the retrieved chunks."
            else:
                reason = (
                    f"Top rerank score {top_score:.4f} is below the minimum "
                    f"threshold {self.settings.min_rerank_score:.4f}."
                )
            return LLMGenerationOutput(
                answer=(
                    "I cannot answer this question because the retrieved "
                    "policy context is not relevant enough."
                ),
                abstained=True,
                abstention_reason=reason,
                citations=[],
                abstention_stage="pre_llm_threshold",
                context_chunks_used=0,
            )
        return None

    def _select_context_chunks(
        self,
        chunks: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:
        ranked_chunks = sorted(
            chunks,
            key=lambda chunk: (
                chunk.rerank_score
                if chunk.rerank_score is not None
                else float("-inf")
            ),
            reverse=True,
        )
        top_chunk = ranked_chunks[0]
        remaining_chunks = [
            chunk
            for chunk in ranked_chunks[1:]
            if chunk.rerank_score is not None
            and chunk.rerank_score >= self.settings.context_min_rerank_score
        ]
        selected_chunks = [top_chunk, *remaining_chunks]
        return selected_chunks[: self.settings.max_context_chunks]

    def _stream_chat(self, url: str, payload: dict[str, Any]) -> str:
        content_parts: list[str] = []
        saw_done = False
        done_reason: Any = None
        try:
            with self._client.stream(
                "POST",
                url,
                json=payload,
                timeout=self.settings.ollama_timeout_seconds,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.strip():
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise RuntimeError(
                            "Ollama returned an invalid NDJSON stream line"
                        ) from exc
                    if not isinstance(event, dict):
                        _raise_runtime_error(
                            "Ollama returned an unexpected stream event"
                        )
                    error = event.get("error")
                    if error:
                        raise RuntimeError(f"Ollama returned an error: {error}")
                    message = event.get("message")
                    if isinstance(message, dict):
                        content = message.get("content")
                        if isinstance(content, str):
                            content_parts.append(content)
                    if event.get("done") is True:
                        saw_done = True
                        done_reason = event.get("done_reason")
                        break
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Ollama request failed: {exc}") from exc

        if not saw_done:
            _raise_runtime_error("Ollama stream ended before done=true")
        if done_reason == "length":
            _raise_runtime_error(
                "Ollama output truncated at num_predict limit before closing JSON."
            )
        return "".join(content_parts)

    @staticmethod
    def _parse_generation_output(content: str) -> LLMResponseSchema:
        try:
            return LLMResponseSchema.model_validate_json(content)
        except ValidationError as exc:
            raise RuntimeError(
                f"Ollama returned invalid generation output: {exc}"
            ) from exc

    @staticmethod
    def _verify_citations(
        output: LLMGenerationOutput,
        chunks: list[RetrievedChunk],
    ) -> LLMGenerationOutput:
        allowed_sources = {
            (
                _normalize_policy_id(chunk.policy_id),
                _normalize_version(chunk.version),
                int(chunk.page_number),
            )
            for chunk in chunks
        }
        verified_citations = []
        dropped_citations = []
        for citation in output.citations:
            normalized_citation = (
                _normalize_policy_id(citation.policy_id),
                _normalize_version(citation.version),
                int(citation.page_number),
            )
            if normalized_citation in allowed_sources:
                verified_citations.append(citation)
            else:
                dropped_citations.append(citation)

        if dropped_citations:
            dropped_descriptions = [
                f"{citation.policy_id} version={citation.version} "
                f"page={citation.page_number}"
                for citation in dropped_citations
            ]
            logger.warning(
                "Dropped %d LLM citation(s) not matching retrieved context: %s",
                len(dropped_citations),
                "; ".join(dropped_descriptions),
            )

        context_chunks_used = len(chunks)
        if output.abstained:
            return output.model_copy(
                update={
                    "citations": verified_citations,
                    "abstention_stage": "llm_refusal",
                    "context_chunks_used": context_chunks_used,
                }
            )

        if not verified_citations:
            return output.model_copy(
                update={
                    "answer": SAFE_REFUSAL_ANSWER,
                    "abstained": True,
                    "abstention_reason": (
                        "The generated answer had no citations matching the "
                        "retrieved policy context."
                    ),
                    "citations": [],
                    "abstention_stage": "post_llm_citation_check",
                    "context_chunks_used": context_chunks_used,
                }
            )

        return output.model_copy(
            update={
                "citations": verified_citations,
                "abstention_stage": "none",
                "context_chunks_used": context_chunks_used,
            }
        )


def _normalize_policy_id(policy_id: str) -> str:
    return policy_id.strip().upper()


def _normalize_version(version: str) -> str:
    return version.strip().lstrip("vV")


def _raise_runtime_error(message: str) -> NoReturn:
    raise RuntimeError(message)
