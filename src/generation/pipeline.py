"""End-to-end retrieval, reranking, and grounded generation pipeline."""

from __future__ import annotations

import argparse
import time
from types import TracebackType
from typing import Self

from src.config import Settings
from src.generation.generator import OllamaComplianceGenerator
from src.generation.models import ComplianceAnswer
from src.retrieval.models import RetrievedChunk
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.retriever import HybridRetriever


class ComplianceRAGPipeline:
    """Orchestrate hybrid retrieval, reranking, and guarded generation."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        retriever: HybridRetriever | None = None,
        reranker: CrossEncoderReranker | None = None,
        generator: OllamaComplianceGenerator | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self._owns_retriever = retriever is None
        self._owns_generator = generator is None
        self._retriever = (
            retriever
            if retriever is not None
            else HybridRetriever(self.settings)
        )
        self._reranker = (
            reranker
            if reranker is not None
            else CrossEncoderReranker(self.settings)
        )
        self._generator = (
            generator
            if generator is not None
            else OllamaComplianceGenerator(self.settings)
        )

    def run(
        self,
        query: str,
        *,
        active_only: bool = True,
        policy_id: str | None = None,
    ) -> ComplianceAnswer:
        """Execute retrieval, reranking, and generation for one query."""
        started_at = time.perf_counter()
        candidates = self._retriever.retrieve(
            query,
            active_only=active_only,
            policy_id=policy_id,
        )
        reranked_chunks = self._reranker.rerank(query, candidates)
        top_rerank_score = _top_rerank_score(reranked_chunks)
        generation = self._generator.generate(query, reranked_chunks)
        latency_ms = (time.perf_counter() - started_at) * 1000.0

        return ComplianceAnswer(
            query=query,
            answer=generation.answer,
            abstained=generation.abstained,
            abstention_reason=generation.abstention_reason,
            citations=generation.citations,
            top_rerank_score=top_rerank_score,
            retrieved_chunks=reranked_chunks,
            model_name=self.settings.ollama_model_name,
            latency_ms=latency_ms,
        )

    def warmup(self) -> bool:
        """Pre-load the Ollama model before running queries."""
        return self._generator.warmup()

    def close(self) -> None:
        """Close resources owned by this pipeline."""
        if self._owns_retriever:
            self._retriever.close()
        if self._owns_generator:
            self._generator.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def _top_rerank_score(chunks: list[RetrievedChunk]) -> float | None:
    scores = [
        chunk.rerank_score
        for chunk in chunks
        if chunk.rerank_score is not None
    ]
    return max(scores) if scores else None


def main() -> None:
    """Run the full RAG pipeline for a query and print a readable summary."""
    parser = argparse.ArgumentParser(
        description="Run grounded policy retrieval, reranking, and generation."
    )
    parser.add_argument("query", help="Natural-language policy question")
    args = parser.parse_args()

    settings = Settings()
    with ComplianceRAGPipeline(settings) as pipeline:
        warmup = getattr(pipeline, "warmup", None)
        if callable(warmup) and not warmup():
            print("warning: Ollama warmup failed; attempting query anyway.")
        answer = pipeline.run(args.query)

    print(f"query: {answer.query}")
    print(f"abstained: {answer.abstained}")
    if answer.abstention_reason is not None:
        print(f"abstention_reason: {answer.abstention_reason}")
    print(f"top_rerank_score: {answer.top_rerank_score}")
    print(f"latency_ms: {answer.latency_ms:.2f}")
    print(f"model_name: {answer.model_name}")
    print(f"answer: {answer.answer}")
    print("citations:")
    if not answer.citations:
        print("  (none)")
    for citation in answer.citations:
        print(
            f"  - policy_id={citation.policy_id} version={citation.version} "
            f"page_number={citation.page_number} quote={citation.quote}"
        )


if __name__ == "__main__":
    main()
