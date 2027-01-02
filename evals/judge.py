"""Optional LLM-as-a-Judge faithfulness scoring for eval responses."""

from __future__ import annotations

import json
import os
from types import TracebackType
from typing import Any, NoReturn, Self

import httpx
from pydantic import BaseModel, Field, ValidationError

from src.config import Settings
from src.retrieval.models import RetrievedChunk

DEFAULT_JUDGE_BASE_URL = "http://localhost:11434"
DEFAULT_JUDGE_MODEL = "qwen2.5:7b"

JUDGE_SYSTEM_PROMPT = """You are a strict faithfulness evaluator for a policy
compliance assistant. Compare the candidate answer against only the retrieved
policy context supplied in the user message.

Judge whether every factual claim in the answer is strictly supported by the
retrieved context. Penalize unsupported numbers, invented rules, claims from
outside the context, and contradictions. Do not use outside knowledge.

Return only valid JSON matching this schema:
{"score": float between 0.0 and 1.0, "grounded": bool, "reason": string}
where 1.0 means fully grounded and 0.0 means unsupported or fabricated."""


class FaithfulnessVerdict(BaseModel):
    """Structured faithfulness judgment returned by the judge model."""

    score: float = Field(ge=0.0, le=1.0)
    grounded: bool
    reason: str


class FaithfulnessJudge:
    """Score answer groundedness with an optional external LLM judge."""

    def __init__(
        self,
        client: httpx.Client | None = None,
        *,
        settings: Settings | None = None,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
    ) -> None:
        env_base_url = os.getenv("EVAL_JUDGE_BASE_URL") or os.getenv(
            "OLLAMA_BASE_URL"
        )
        fallback_base_url = (
            settings.ollama_base_url
            if settings is not None
            else DEFAULT_JUDGE_BASE_URL
        )
        self.base_url = (
            base_url or env_base_url or fallback_base_url
        ).rstrip("/")

        env_model = os.getenv("EVAL_JUDGE_MODEL") or os.getenv(
            "OLLAMA_MODEL_NAME"
        )
        fallback_model = (
            settings.ollama_model_name
            if settings is not None
            else DEFAULT_JUDGE_MODEL
        )
        self.model = model or env_model or fallback_model

        if api_key is not None:
            self.api_key = api_key or None
        else:
            self.api_key = os.getenv("EVAL_JUDGE_API_KEY") or None

        fallback_timeout = (
            settings.ollama_timeout_seconds
            if settings is not None
            else 180.0
        )
        self.timeout = timeout if timeout is not None else fallback_timeout
        self._owns_client = client is None
        self._client = client if client is not None else httpx.Client()

    def evaluate(
        self,
        query: str,
        answer: str,
        chunks: list[RetrievedChunk],
    ) -> FaithfulnessVerdict:
        """Judge whether the answer is strictly supported by fetched chunks."""
        messages = self._build_messages(query, answer, chunks)
        if self.api_key:
            content = self._call_openai_compatible(messages)
        else:
            content = self._call_ollama(messages)
        return self._parse_verdict(content)

    def score(
        self,
        query: str,
        answer: str,
        chunks: list[RetrievedChunk],
    ) -> FaithfulnessVerdict:
        """Alias for evaluate() for readable call sites."""
        return self.evaluate(query, answer, chunks)

    def close(self) -> None:
        """Close the HTTP client when owned by this judge."""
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

    @staticmethod
    def _build_messages(
        query: str,
        answer: str,
        chunks: list[RetrievedChunk],
    ) -> list[dict[str, str]]:
        source_blocks = [
            (
                f"[Source {index} | policy_id={chunk.policy_id} | "
                f"version={chunk.version} | page={chunk.page_number}]\n"
                f"{chunk.content}"
            )
            for index, chunk in enumerate(chunks, start=1)
        ]
        context = "\n\n".join(source_blocks)
        user_prompt = (
            "<user_question>\n"
            f"{query}\n"
            "</user_question>\n\n"
            "<retrieved_context>\n"
            f"{context}\n"
            "</retrieved_context>\n\n"
            "<candidate_answer>\n"
            f"{answer}\n"
            "</candidate_answer>\n\n"
            "Return only the JSON verdict with score, grounded, and reason."
        )
        return [
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

    def _call_ollama(self, messages: list[dict[str, str]]) -> str:
        url = f"{self.base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": FaithfulnessVerdict.model_json_schema(),
            "options": {"temperature": 0.0, "num_predict": 256},
        }
        try:
            response = self._client.post(
                url,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            response_data = response.json()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Judge request failed: {exc}") from exc
        except ValueError as exc:
            raise RuntimeError("Judge returned a non-JSON response") from exc

        if not isinstance(response_data, dict):
            _raise_runtime_error("Judge returned an unexpected response payload")
        error = response_data.get("error")
        if error:
            raise RuntimeError(f"Judge returned an error: {error}")
        message = response_data.get("message")
        if not isinstance(message, dict):
            _raise_runtime_error("Judge response is missing the message object")
        content = message.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, dict):
            return json.dumps(content)
        _raise_runtime_error(
            "Judge response message content is missing or invalid"
        )

    def _call_openai_compatible(self, messages: list[dict[str, str]]) -> str:
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            response = self._client.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            response_data = response.json()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Judge request failed: {exc}") from exc
        except ValueError as exc:
            raise RuntimeError("Judge returned a non-JSON response") from exc

        if not isinstance(response_data, dict):
            _raise_runtime_error("Judge returned an unexpected response payload")
        choices = response_data.get("choices")
        if not isinstance(choices, list) or not choices:
            _raise_runtime_error("Judge response is missing choices")
        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            _raise_runtime_error("Judge response choice is invalid")
        message = first_choice.get("message")
        if not isinstance(message, dict):
            _raise_runtime_error("Judge response is missing the message object")
        content = message.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, dict):
            return json.dumps(content)
        _raise_runtime_error(
            "Judge response message content is missing or invalid"
        )

    @staticmethod
    def _parse_verdict(content: str) -> FaithfulnessVerdict:
        try:
            verdict = FaithfulnessVerdict.model_validate_json(content)
        except ValidationError as exc:
            raise RuntimeError(f"Judge returned invalid verdict: {exc}") from exc
        return verdict


def _raise_runtime_error(message: str) -> NoReturn:
    raise RuntimeError(message)
