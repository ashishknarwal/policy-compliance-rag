"""Cross-encoder reranking for retrieved policy chunks."""

from __future__ import annotations

import math
from typing import Any

from sentence_transformers import CrossEncoder

from src.config import Settings
from src.retrieval.models import RetrievedChunk


class CrossEncoderReranker:
    """Score and rank retrieved chunks with a cross-encoder model."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        model: CrossEncoder | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self._model = (
            model if model is not None else CrossEncoder(self.settings.reranker_model_name)
        )

    def rerank(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        *,
        top_n: int | None = None,
    ) -> list[RetrievedChunk]:
        """Rerank candidate chunks and return the highest-scoring top N."""
        if not chunks:
            return []

        resolved_top_n = (
            self.settings.rerank_top_n if top_n is None else top_n
        )
        if resolved_top_n <= 0:
            raise ValueError("top_n must be positive")

        pairs = [(query, chunk.content) for chunk in chunks]
        raw_logits: Any = self._model.predict(
            pairs,
            show_progress_bar=False,
            convert_to_numpy=True,
            activation_fn=_identity_activation,
        )
        logits = _coerce_logits(raw_logits, len(chunks))

        scored_chunks = [
            chunk.model_copy(update={"rerank_score": _sigmoid(logit)})
            for chunk, logit in zip(chunks, logits, strict=True)
        ]
        scored_chunks.sort(
            key=lambda chunk: (
                chunk.rerank_score if chunk.rerank_score is not None else 0.0
            ),
            reverse=True,
        )
        return scored_chunks[:resolved_top_n]


def _identity_activation(logits: Any) -> Any:
    return logits


def _sigmoid(logit: float) -> float:
    return 1.0 / (1.0 + math.exp(-logit))


def _coerce_logits(raw_logits: Any, expected_count: int) -> list[float]:
    values: Any = (
        raw_logits.tolist() if hasattr(raw_logits, "tolist") else raw_logits
    )
    if isinstance(values, (int, float)):
        values = [values]
    try:
        items = list(values)
    except TypeError as exc:
        raise ValueError("CrossEncoder returned non-iterable logits") from exc

    logits: list[float] = []
    for item in items:
        if isinstance(item, (list, tuple)):
            if len(item) != 1:
                raise ValueError(
                    f"Expected one raw logit per candidate, got {len(item)}"
                )
            item = item[0]
        logits.append(float(item))

    if len(logits) != expected_count:
        raise ValueError(
            f"CrossEncoder returned {len(logits)} logits for "
            f"{expected_count} candidates"
        )
    return logits
