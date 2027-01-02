"""Hybrid BM25 + vector retrieval over Azure AI Search."""

from __future__ import annotations

import argparse
from types import TracebackType
from typing import Any, Self

from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from sentence_transformers import SentenceTransformer

from src.config import Settings
from src.retrieval.models import RetrievedChunk
from src.retrieval.reranker import CrossEncoderReranker

BGE_QUERY_INSTRUCTION = (
    "Represent this sentence for searching relevant passages: "
)
VECTOR_FIELD = "content_vector"
SELECT_FIELDS = (
    "id",
    "content",
    "policy_id",
    "version",
    "effective_date",
    "is_active",
    "page_number",
)


class HybridRetriever:
    """Retrieve candidate policy chunks using BM25 and vector search."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        search_client: SearchClient | None = None,
        embedding_model: SentenceTransformer | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self._credential: DefaultAzureCredential | None = None
        self._owns_search_client = search_client is None

        if search_client is None:
            self._credential = DefaultAzureCredential()
            self._search_client = SearchClient(
                endpoint=str(self.settings.azure_search_endpoint),
                index_name=self.settings.azure_search_index_name,
                credential=self._credential,
            )
        else:
            self._search_client = search_client

        self._embedding_model = (
            embedding_model
            if embedding_model is not None
            else SentenceTransformer(self.settings.embedding_model_name)
        )

    def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        active_only: bool = True,
        policy_id: str | None = None,
    ) -> list[RetrievedChunk]:
        """Run hybrid search and map Azure Search hits to retrieved chunks."""
        resolved_top_k = (
            self.settings.retrieval_top_k if top_k is None else top_k
        )
        if resolved_top_k <= 0:
            raise ValueError("top_k must be positive")

        query_vector = self.embed_query(query)
        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=resolved_top_k,
            fields=VECTOR_FIELD,
        )
        results = self._search_client.search(
            search_text=query,
            vector_queries=[vector_query],
            filter=build_odata_filter(
                active_only=active_only,
                policy_id=policy_id,
            ),
            select=list(SELECT_FIELDS),
            top=resolved_top_k,
        )
        return [self._map_result(result) for result in results]

    def embed_query(self, query: str) -> list[float]:
        """Embed a query with the BGE retrieval instruction and normalization."""
        vector_query_text = f"{BGE_QUERY_INSTRUCTION}{query}"
        encoded: Any = self._embedding_model.encode(
            vector_query_text,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        raw_vector = encoded.tolist() if hasattr(encoded, "tolist") else encoded
        vector = [float(value) for value in raw_vector]
        if len(vector) != self.settings.embedding_dimensions:
            raise ValueError(
                f"Query embedding has {len(vector)} dimensions; expected "
                f"{self.settings.embedding_dimensions}"
            )
        return vector

    def close(self) -> None:
        """Close clients owned by this retriever."""
        if self._owns_search_client:
            self._search_client.close()
        if self._credential is not None:
            self._credential.close()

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
    def _map_result(result: dict[str, Any]) -> RetrievedChunk:
        return RetrievedChunk(
            id=str(result["id"]),
            content=str(result["content"]),
            policy_id=str(result["policy_id"]),
            version=str(result["version"]),
            effective_date=str(result["effective_date"]),
            is_active=bool(result["is_active"]),
            page_number=int(result["page_number"]),
            search_score=float(result.get("@search.score", 0.0)),
        )


def build_odata_filter(
    *,
    active_only: bool = True,
    policy_id: str | None = None,
) -> str | None:
    """Build the OData filter for active status and optional policy ID."""
    clauses: list[str] = []
    if active_only:
        clauses.append("is_active eq true")
    if policy_id:
        escaped_policy_id = policy_id.replace("'", "''")
        clauses.append(f"policy_id eq '{escaped_policy_id}'")
    return " and ".join(clauses) or None


def main() -> None:
    """Retrieve and rerank policy chunks for a query from the CLI."""
    parser = argparse.ArgumentParser(
        description="Run hybrid policy retrieval followed by cross-encoder reranking."
    )
    parser.add_argument("query", help="Natural-language search query")
    parser.add_argument(
        "--include-superseded",
        action="store_true",
        help="Include superseded policy versions in retrieval",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=None,
        help="Number of reranked chunks to print (default: RERANK_TOP_N)",
    )
    args = parser.parse_args()

    settings = Settings()
    active_only = not args.include_superseded
    with HybridRetriever(settings) as retriever:
        candidates = retriever.retrieve(
            args.query,
            active_only=active_only,
        )

    reranker = CrossEncoderReranker(settings)
    ranked_chunks = reranker.rerank(
        args.query,
        candidates,
        top_n=args.top_n,
    )

    print(f"Query: {args.query}")
    print(
        f"Retrieved {len(candidates)} candidate(s); "
        f"showing {len(ranked_chunks)} ranked result(s)."
    )
    if not ranked_chunks:
        print("No chunks met the rerank criteria.")
        return

    for rank, chunk in enumerate(ranked_chunks, start=1):
        rerank_score = (
            chunk.rerank_score if chunk.rerank_score is not None else 0.0
        )
        flattened_content = " ".join(chunk.content.split())
        preview = flattened_content[:200]
        if len(flattened_content) > 200:
            preview = f"{preview}..."
        print(
            f"\n[{rank}] policy_id={chunk.policy_id} "
            f"version={chunk.version} is_active={chunk.is_active} "
            f"page_number={chunk.page_number}"
        )
        print(
            f"    search_score={chunk.search_score:.4f} "
            f"rerank_score={rerank_score:.4f}"
        )
        print(f"    content: {preview}")


if __name__ == "__main__":
    main()
