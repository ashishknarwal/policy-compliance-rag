"""End-to-end ingestion pipeline from Azure Blob Storage to Azure AI Search."""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any

from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.storage.blob import BlobServiceClient, ContainerClient
from sentence_transformers import SentenceTransformer

from src.config import Settings
from src.ingestion.chunker import chunk_document
from src.ingestion.models import PolicyChunk
from src.ingestion.parser import parse_document

SUPPORTED_BLOB_SUFFIXES = frozenset({".md", ".pdf"})
UPLOAD_BATCH_SIZE = 100


def ingest_policies(
    settings: Settings,
    *,
    upload_batch_size: int = UPLOAD_BATCH_SIZE,
) -> int:
    """Download, parse, chunk, embed, and upload all policy blobs."""
    if upload_batch_size <= 0:
        raise ValueError("upload_batch_size must be positive")

    with (
        DefaultAzureCredential() as credential,
        BlobServiceClient(
            account_url=str(settings.azure_storage_account_url),
            credential=credential,
        ) as blob_service_client,
        SearchClient(
            endpoint=str(settings.azure_search_endpoint),
            index_name=settings.azure_search_index_name,
            credential=credential,
        ) as search_client,
    ):
        container_client = blob_service_client.get_container_client(
            settings.azure_storage_container_name
        )
        blob_names = list_policy_blob_names(container_client)
        print(
            f"Found {len(blob_names)} policy blob(s) in container "
            f"'{settings.azure_storage_container_name}'."
        )

        total_indexed = 0
        if blob_names:
            model = SentenceTransformer(settings.embedding_model_name)
            with tempfile.TemporaryDirectory(prefix="policy-indexer-") as temp_dir:
                temp_root = Path(temp_dir)
                for blob_name in blob_names:
                    local_path = temp_root / PurePosixPath(blob_name).name
                    try:
                        download_blob_to_file(
                            container_client,
                            blob_name,
                            local_path,
                        )
                        document = parse_document(local_path)
                        chunks = chunk_document(document)
                    finally:
                        local_path.unlink(missing_ok=True)

                    if chunks:
                        embeddings = embed_chunks(
                            model,
                            chunks,
                            settings.embedding_dimensions,
                        )
                        documents = build_search_documents(chunks, embeddings)
                        indexed_count = upload_documents(
                            search_client,
                            documents,
                            batch_size=upload_batch_size,
                        )
                    else:
                        indexed_count = 0

                    total_indexed += indexed_count
                    print(
                        f"{blob_name}: policy_id={document.metadata.policy_id}, "
                        f"is_active={document.metadata.is_active}, "
                        f"chunks={len(chunks)}"
                    )

        print(f"Total indexed chunks: {total_indexed}")
        return total_indexed


def list_policy_blob_names(container_client: ContainerClient) -> list[str]:
    """Return sorted .md and .pdf blob names from the container."""
    return sorted(
        blob.name
        for blob in container_client.list_blobs()
        if PurePosixPath(blob.name).suffix.lower() in SUPPORTED_BLOB_SUFFIXES
    )


def download_blob_to_file(
    container_client: ContainerClient,
    blob_name: str,
    destination: Path,
) -> Path:
    """Download a blob into a local path that keeps the blob's filename."""
    with destination.open("wb") as file_handle:
        container_client.download_blob(blob_name).readinto(file_handle)
    return destination


def embed_chunks(
    model: SentenceTransformer,
    chunks: list[PolicyChunk],
    expected_dimensions: int,
) -> list[list[float]]:
    """Embed chunk content as normalized document vectors."""
    if not chunks:
        return []

    encoded = model.encode(
        [chunk.content for chunk in chunks],
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    raw_vectors: Any = (
        encoded.tolist() if hasattr(encoded, "tolist") else encoded
    )
    vectors = [[float(value) for value in vector] for vector in raw_vectors]

    if len(vectors) != len(chunks):
        raise ValueError(
            f"Embedding count mismatch: got {len(vectors)} vectors for "
            f"{len(chunks)} chunks"
        )
    for chunk, vector in zip(chunks, vectors, strict=True):
        if len(vector) != expected_dimensions:
            raise ValueError(
                f"Embedding for chunk {chunk.id!r} has {len(vector)} "
                f"dimensions; expected {expected_dimensions}"
            )
    return vectors


def build_search_document(
    chunk: PolicyChunk,
    embedding: Sequence[float],
) -> dict[str, Any]:
    """Map a chunk strictly to the eight policies-index fields."""
    return {
        "id": chunk.id,
        "content": chunk.content,
        "content_vector": [float(value) for value in embedding],
        "policy_id": chunk.policy_id,
        "version": chunk.version,
        "effective_date": chunk.effective_date,
        "is_active": chunk.is_active,
        "page_number": chunk.page_number,
    }


def build_search_documents(
    chunks: list[PolicyChunk],
    embeddings: Sequence[Sequence[float]],
) -> list[dict[str, Any]]:
    """Combine chunks and embeddings into search index documents."""
    if len(chunks) != len(embeddings):
        raise ValueError(
            f"Chunk/embedding count mismatch: {len(chunks)} chunks and "
            f"{len(embeddings)} embeddings"
        )
    return [
        build_search_document(chunk, embedding)
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    ]


def upload_documents(
    search_client: SearchClient,
    documents: list[dict[str, Any]],
    batch_size: int = UPLOAD_BATCH_SIZE,
) -> int:
    """Batch merge-or-upload documents and verify every indexing result."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    indexed_count = 0
    for start in range(0, len(documents), batch_size):
        batch = documents[start : start + batch_size]
        results = search_client.merge_or_upload_documents(documents=batch)
        if len(results) != len(batch):
            raise RuntimeError(
                f"Azure AI Search returned {len(results)} results for a batch "
                f"of {len(batch)} documents"
            )

        failures = [
            f"{result.key} (status={result.status_code}): "
            f"{result.error_message or 'unknown error'}"
            for result in results
            if not result.succeeded
        ]
        if failures:
            raise RuntimeError(
                f"Azure AI Search failed to index {len(failures)} of "
                f"{len(batch)} documents: {'; '.join(failures)}"
            )
        indexed_count += len(batch)

    return indexed_count


def main() -> None:
    """Run the ingestion pipeline from environment configuration."""
    settings = Settings()
    ingest_policies(settings)


if __name__ == "__main__":
    main()
