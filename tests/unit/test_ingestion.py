"""Unit tests for ingestion parsing, chunking, and indexer payload mapping."""

from __future__ import annotations

import re
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any, BinaryIO, Self

import pytest

from src.config import Settings
from src.ingestion import indexer
from src.ingestion.chunker import chunk_document
from src.ingestion.models import (
    ParsedDocument,
    ParsedPage,
    PolicyChunk,
    PolicyMetadata,
)
from src.ingestion.parser import parse_markdown, parse_pdf

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MARKDOWN_DIR = PROJECT_ROOT / "data" / "raw_policies" / "markdown"
PDF_DIR = PROJECT_ROOT / "data" / "raw_policies" / "pdf"

ACTIVE_POLICY_STEM = (
    "POL-FIN-042_v4-0_travel-and-expense-reimbursement-policy-2026"
)
SUPERSEDED_POLICY_STEM = (
    "POL-FIN-042_v3-0_travel-and-expense-reimbursement-policy-2024_SUPERSEDED"
)
ACTIVE_MARKDOWN_PATH = MARKDOWN_DIR / f"{ACTIVE_POLICY_STEM}.md"
SUPERSEDED_MARKDOWN_PATH = MARKDOWN_DIR / f"{SUPERSEDED_POLICY_STEM}.md"
ACTIVE_PDF_PATH = PDF_DIR / f"{ACTIVE_POLICY_STEM}.pdf"
SUPERSEDED_PDF_PATH = PDF_DIR / f"{SUPERSEDED_POLICY_STEM}.pdf"

SEARCH_KEY_RE = re.compile(r"^[A-Za-z0-9_\-=]+$")
CONTEXT_HEADER_RE = re.compile(
    r"^\[POL-[A-Z]{2,}-\d+ v\d+(?:\.\d+)* \| Section: [^\]\n]+\]\n\n"
)
SCHEMA_FIELDS = {
    "id",
    "content",
    "content_vector",
    "policy_id",
    "version",
    "effective_date",
    "is_active",
    "page_number",
}


def _synthetic_metadata(policy_id: str = "POL-FIN-042") -> PolicyMetadata:
    return PolicyMetadata(
        policy_id=policy_id,
        title="Synthetic Policy",
        version="4.0",
        effective_date="2026-01-01",
        is_active=True,
        source_file="synthetic.md",
    )


@pytest.fixture(scope="module")
def active_markdown_doc() -> ParsedDocument:
    return parse_markdown(ACTIVE_MARKDOWN_PATH)


@pytest.fixture(scope="module")
def superseded_markdown_doc() -> ParsedDocument:
    return parse_markdown(SUPERSEDED_MARKDOWN_PATH)


@pytest.fixture(scope="module")
def active_pdf_doc() -> ParsedDocument:
    return parse_pdf(ACTIVE_PDF_PATH)


@pytest.fixture(scope="module")
def superseded_pdf_doc() -> ParsedDocument:
    return parse_pdf(SUPERSEDED_PDF_PATH)


def test_parse_markdown_extracts_frontmatter(
    active_markdown_doc: ParsedDocument,
) -> None:
    metadata = active_markdown_doc.metadata

    assert metadata.policy_id == "POL-FIN-042"
    assert metadata.title == (
        "Travel and Expense Reimbursement Policy (2026 Edition)"
    )
    assert metadata.version == "4.0"
    assert metadata.effective_date == "2026-01-01"
    assert metadata.is_active is True
    assert metadata.source_file == ACTIVE_MARKDOWN_PATH.name
    assert [page.page_number for page in active_markdown_doc.pages] == [1]


def test_parse_markdown_marks_superseded_policy_inactive(
    superseded_markdown_doc: ParsedDocument,
) -> None:
    metadata = superseded_markdown_doc.metadata

    assert metadata.policy_id == "POL-FIN-042"
    assert metadata.version == "3.0"
    assert metadata.effective_date == "2024-02-15"
    assert metadata.is_active is False


def test_parse_markdown_preserves_headings_and_tables(
    active_markdown_doc: ParsedDocument,
) -> None:
    page_text = active_markdown_doc.pages[0].text
    expected_table = (
        "| Field | Detail |\n"
        "|---|---|\n"
        "| Document ID | POL-FIN-042 |\n"
        "| Version | 4.0 (2026 Edition) |\n"
        "| Status | Active — supersedes POL-FIN-042 v3.0 (2024 Edition) |\n"
        "| Effective date | January 1, 2026 |\n"
        "| Policy owner | Vice President, Finance Operations "
        "(Expense Management) |\n"
        "| Approved by | Chief Financial Officer on December 5, 2025 |\n"
        "| Next scheduled review | January 2027 |\n"
        "| Questions | Expense Management at `ap@alderton.example` or the "
        "#expense-help channel |"
    )

    assert (
        "# POL-FIN-042 — Travel and Expense Reimbursement Policy (2026 Edition)"
        in page_text
    )
    assert "## Document Control" in page_text
    assert expected_table in page_text
    assert "document_id:" not in page_text


def test_parse_pdf_extracts_metadata_and_page_numbers(
    active_pdf_doc: ParsedDocument,
) -> None:
    metadata = active_pdf_doc.metadata

    assert metadata.policy_id == "POL-FIN-042"
    assert metadata.title == (
        "Travel and Expense Reimbursement Policy (2026 Edition)"
    )
    assert metadata.version == "4.0"
    assert metadata.effective_date == "2026-01-01"
    assert metadata.is_active is True
    assert metadata.source_file == ACTIVE_PDF_PATH.name

    page_numbers = [page.page_number for page in active_pdf_doc.pages]
    assert len(page_numbers) > 1
    assert page_numbers == list(range(1, len(page_numbers) + 1))
    assert all(page_number >= 1 for page_number in page_numbers)


def test_parse_pdf_marks_superseded_policy_inactive(
    superseded_pdf_doc: ParsedDocument,
) -> None:
    metadata = superseded_pdf_doc.metadata

    assert metadata.policy_id == "POL-FIN-042"
    assert metadata.version == "3.0"
    assert metadata.effective_date == "2024-02-15"
    assert metadata.is_active is False

    page_one = superseded_pdf_doc.pages[0].text
    assert "| Field | Detail |" in page_one
    assert "| Document ID | POL-FIN-042 |" in page_one
    assert (
        "| Status | Superseded by POL-FIN-042 v4.0 (2026 Edition) |"
        in page_one
    )


def test_parse_pdf_preserves_tables(active_pdf_doc: ParsedDocument) -> None:
    page_one = active_pdf_doc.pages[0].text
    page_two = active_pdf_doc.pages[1].text

    assert "## Document Control" in page_one
    assert "| Field | Detail |" in page_one
    assert "| --- | --- |" in page_one
    assert "| Document ID | POL-FIN-042 |" in page_one
    assert "| Effective date | January 1, 2026 |" in page_one

    assert "| Term | Definition |" in page_two
    assert (
        "| Expense report | A submitted group of expenses in ExpenseHub, "
        "covering one trip or one calendar month, whichever is shorter. |"
        in page_two
    )


def test_chunk_document_keeps_tables_atomic() -> None:
    table = "\n".join(
        [
            "| Rule | Description |",
            "| --- | --- |",
            *[
                f"| R{index} | Policy rule {index} requires complete review "
                "and documented approval. |"
                for index in range(1, 9)
            ],
        ]
    )
    document = ParsedDocument(
        metadata=_synthetic_metadata(),
        pages=[ParsedPage(page_number=1, text=f"## Rules\n\n{table}")],
    )

    chunks = chunk_document(document, chunk_size=220, chunk_overlap=30)

    assert len(chunks) == 1
    assert chunks[0].section_heading == "Rules"
    assert chunks[0].content == (
        f"[POL-FIN-042 v4.0 | Section: Rules]\n\n{table}"
    )
    assert all(f"| R{index} |" in chunks[0].content for index in range(1, 9))


def test_chunk_document_splits_long_text_with_overlap() -> None:
    sentences = [
        f"Policy requirement number {index} describes a specific compliance "
        "rule that every employee and manager must follow without exception."
        for index in range(12)
    ]
    paragraph = " ".join(sentences)
    document = ParsedDocument(
        metadata=_synthetic_metadata(),
        pages=[
            ParsedPage(
                page_number=1,
                text=f"## Section A\n\n{paragraph}",
            )
        ],
    )

    chunks = chunk_document(document, chunk_size=240, chunk_overlap=50)
    prefix = "[POL-FIN-042 v4.0 | Section: Section A]\n\n"

    assert len(chunks) > 1
    assert all(chunk.content.startswith(prefix) for chunk in chunks)
    assert all(len(chunk.content) <= 240 for chunk in chunks)

    bodies = [chunk.content[len(prefix) :] for chunk in chunks]
    overlaps: list[int] = []
    for previous, following in pairwise(bodies):
        overlap = 0
        max_overlap = min(len(previous), len(following), 50)
        for size in range(max_overlap, 0, -1):
            if previous.endswith(following[:size]):
                overlap = size
                break
        overlaps.append(overlap)

    assert any(overlap >= 20 for overlap in overlaps)
    assert all(0 <= overlap <= 50 for overlap in overlaps)


@pytest.mark.parametrize(
    "document_fixture",
    ["active_markdown_doc", "active_pdf_doc"],
)
def test_chunk_document_prefixes_context_and_uses_safe_ids(
    request: pytest.FixtureRequest,
    document_fixture: str,
) -> None:
    document: ParsedDocument = request.getfixturevalue(document_fixture)
    chunks = chunk_document(document)

    assert chunks
    for chunk in chunks:
        section = chunk.section_heading or "General"
        expected_prefix = (
            f"[{chunk.policy_id} v{chunk.version} | Section: {section}]\n\n"
        )
        assert chunk.content.startswith(expected_prefix), chunk.id
        assert CONTEXT_HEADER_RE.match(chunk.content), chunk.id
        assert SEARCH_KEY_RE.fullmatch(chunk.id), chunk.id

    assert chunks[0].id == "POL-FIN-042_v4-0_p1_c0"


def test_build_search_document_contains_only_schema_fields() -> None:
    chunk = PolicyChunk(
        id="POL-FIN-042_v4-0_p1_c3",
        content="[POL-FIN-042 v4.0 | Section: Rules]\n\nRule text.",
        policy_id="POL-FIN-042",
        version="4.0",
        effective_date="2026-01-01",
        is_active=True,
        page_number=2,
        section_heading="Rules",
        chunk_index=3,
    )
    vector = [0.125] * 384

    document = indexer.build_search_document(chunk, vector)

    assert set(document) == SCHEMA_FIELDS
    assert document == {
        "id": "POL-FIN-042_v4-0_p1_c3",
        "content": "[POL-FIN-042 v4.0 | Section: Rules]\n\nRule text.",
        "content_vector": vector,
        "policy_id": "POL-FIN-042",
        "version": "4.0",
        "effective_date": "2026-01-01",
        "is_active": True,
        "page_number": 2,
    }
    assert "section_heading" not in document
    assert "chunk_index" not in document


def test_ingest_policies_uploads_only_schema_fields_with_mocked_clients(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    markdown_content = """---
document_id: POL-TEST-001
title: Test Policy
version: 1.0
status: Active
effective_date: 2026-01-01
---

# POL-TEST-001 — Test Policy

## 1. Purpose

This paragraph produces a deterministic chunk for the indexer test.

## 2. Rules

| Rule | Value |
| --- | --- |
| A | 1 |
"""
    payload = markdown_content.encode("utf-8")
    uploaded_batches: list[list[dict[str, Any]]] = []
    encode_calls: list[tuple[list[str], dict[str, Any]]] = []
    credential_events: list[str] = []

    class FakeDownload:
        def readinto(self, file_handle: BinaryIO) -> int:
            return file_handle.write(payload)

    class FakeContainerClient:
        def list_blobs(self) -> list[SimpleNamespace]:
            return [
                SimpleNamespace(name="policies/POL-TEST-001_v1-0_test.md"),
                SimpleNamespace(name="README.txt"),
            ]

        def download_blob(self, blob_name: str) -> FakeDownload:
            assert blob_name == "policies/POL-TEST-001_v1-0_test.md"
            return FakeDownload()

    class FakeCredential:
        def __enter__(self) -> Self:
            credential_events.append("enter")
            return self

        def __exit__(self, *args: object) -> bool:
            credential_events.append("exit")
            return False

    class FakeBlobServiceClient:
        def __init__(self, account_url: str, credential: object) -> None:
            assert account_url == "https://example.blob.core.windows.net/"
            assert isinstance(credential, FakeCredential)
            self.account_url = account_url

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def get_container_client(
            self,
            container_name: str,
        ) -> FakeContainerClient:
            assert container_name == "raw-policies"
            return FakeContainerClient()

    class FakeSearchClient:
        def __init__(
            self,
            endpoint: str,
            index_name: str,
            credential: object,
        ) -> None:
            assert endpoint == "https://example.search.windows.net/"
            assert index_name == "policies-index"
            assert isinstance(credential, FakeCredential)

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def merge_or_upload_documents(
            self,
            documents: list[dict[str, Any]],
        ) -> list[SimpleNamespace]:
            uploaded_batches.append(documents)
            return [
                SimpleNamespace(
                    key=document["id"],
                    succeeded=True,
                    status_code=201,
                    error_message=None,
                )
                for document in documents
            ]

    class FakeEncoded:
        def __init__(self, vectors: list[list[float]]) -> None:
            self.vectors = vectors

        def tolist(self) -> list[list[float]]:
            return self.vectors

    class FakeSentenceTransformer:
        def __init__(self, model_name: str) -> None:
            assert model_name == "BAAI/bge-small-en-v1.5"

        def encode(self, inputs: list[str], **kwargs: Any) -> FakeEncoded:
            encode_calls.append((list(inputs), kwargs))
            return FakeEncoded([[0.25] * 384 for _ in inputs])

    monkeypatch.setattr(indexer, "DefaultAzureCredential", FakeCredential)
    monkeypatch.setattr(indexer, "BlobServiceClient", FakeBlobServiceClient)
    monkeypatch.setattr(indexer, "SearchClient", FakeSearchClient)
    monkeypatch.setattr(
        indexer,
        "SentenceTransformer",
        FakeSentenceTransformer,
    )
    settings = Settings(
        azure_storage_account_url="https://example.blob.core.windows.net/",
        azure_storage_container_name="raw-policies",
        azure_search_endpoint="https://example.search.windows.net",
        azure_search_index_name="policies-index",
        embedding_model_name="BAAI/bge-small-en-v1.5",
        embedding_dimensions=384,
    )

    total_indexed = indexer.ingest_policies(settings)

    uploaded_documents = [
        document for batch in uploaded_batches for document in batch
    ]
    assert total_indexed == len(uploaded_documents)
    assert total_indexed > 0
    assert credential_events == ["enter", "exit"]

    assert len(encode_calls) == 1
    encoded_inputs, encode_kwargs = encode_calls[0]
    assert encoded_inputs == [
        document["content"] for document in uploaded_documents
    ]
    assert encode_kwargs["normalize_embeddings"] is True
    assert "prompt" not in encode_kwargs
    assert "prompt_name" not in encode_kwargs

    for document in uploaded_documents:
        assert set(document) == SCHEMA_FIELDS
        assert "section_heading" not in document
        assert "chunk_index" not in document
        assert document["policy_id"] == "POL-TEST-001"
        assert document["version"] == "1.0"
        assert document["effective_date"] == "2026-01-01"
        assert document["is_active"] is True
        assert document["page_number"] == 1
        assert document["content_vector"] == [0.25] * 384
        assert CONTEXT_HEADER_RE.match(document["content"])
