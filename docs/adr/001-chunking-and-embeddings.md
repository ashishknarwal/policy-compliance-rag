# ADR 001: Policy Ingestion, Chunking Strategy & Embedding Model

- **Status:** Accepted
- **Date:** 2027-01-02

## Context
We need to ingest 12 corporate policies and SOPs (including structured tables and a superseded version of POL-FIN-042) into Azure AI Search Free Tier (50 MB limit) for compliance Q&A.

## Decisions
1. **Canonical Source:** Indexed the 12 PDFs from Azure Blob Storage (259 total chunks) rather than both PDF and Markdown copies.
2. **Metadata-Aware Chunking:** Used `chunk_size=1000` characters, `chunk_overlap=150`, heading-aware splitting, atomic Markdown tables, and a `[policy_id version | Section]` prefix on every chunk.
3. **Embedding Model:** Used Hugging Face `BAAI/bge-small-en-v1.5` (384 dimensions, cosine similarity, normalized embeddings).

## Rationale & Trade-offs
- **Why PDFs only (not PDF + Markdown)?** [1–2 sentences: what goes wrong if you index both?]
- **Why keep tables atomic and add a section prefix to each chunk?** [1–2 sentences: how does this help when answering compliance questions?]
- **Why `BAAI/bge-small-en-v1.5` (384-dim) instead of a larger 1536-dim API model?** [1–2 sentences: think local cost, container footprint, and Azure AI Search Free Tier's 50 MB cap.]

## Consequences
- [1–2 bullets on what you will revisit in Milestone 4 if Recall@5 is below 85% — e.g., tuning chunk size or adding table-specific splitting for very wide tables.]