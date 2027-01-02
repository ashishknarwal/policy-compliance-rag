"""Pydantic models for parsed policies and retrieval chunks."""

from pydantic import BaseModel


class PolicyMetadata(BaseModel):
    """Document-level metadata for a policy or procedure."""

    policy_id: str
    title: str
    version: str
    effective_date: str
    is_active: bool
    source_file: str


class ParsedPage(BaseModel):
    """Extracted text for one page of a policy document."""

    page_number: int
    text: str


class ParsedDocument(BaseModel):
    """A parsed policy document with metadata and page content."""

    metadata: PolicyMetadata
    pages: list[ParsedPage]


class PolicyChunk(BaseModel):
    """A metadata-rich chunk ready for embedding and indexing."""

    id: str
    content: str
    policy_id: str
    version: str
    effective_date: str
    is_active: bool
    page_number: int
    section_heading: str | None = None
    chunk_index: int
