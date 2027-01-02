# ADR 001: Policy Ingestion, Chunking Strategy & Embedding Model

- **Status:** Accepted
- **Date:** 2027-01-02

## Context
We need to ingest 12 corporate policies and SOPs (including structured tables and a superseded version of `POL-FIN-042`) into Azure AI Search Free Tier (50 MB storage limit) for grounded compliance Q&A.

## Decisions
1. **Canonical Source:** Indexed the 12 PDFs from Azure Blob Storage (`259` total chunks) rather than both PDF and Markdown copies.
2. **Metadata-Aware Chunking:** Used `chunk_size=1000` characters, `chunk_overlap=150`, heading-aware splitting, atomic Markdown tables, and a `[policy_id version | Section]` prefix on every chunk.
3. **Embedding Model:** Used Hugging Face `BAAI/bge-small-en-v1.5` (384 dimensions, cosine similarity, normalized embeddings).

## Rationale & Trade-offs
- **Why PDFs only (not PDF + Markdown)?** Both folders contain identical policies. Indexing both would create duplicate chunks and ID collisions, whereas PDFs preserve true page numbers for accurate inline citations while keeping Markdown available for unit-test parity checks.
- **Why keep tables atomic and add a section prefix to each chunk?** Compliance rules and financial limits live inside tables; splitting a table mid-row detaches values from their headers and leads to inaccurate answers. Prefixing each chunk with `[policy_id version | Section]` preserves document context when a chunk is retrieved on its own.
- **Why `BAAI/bge-small-en-v1.5` (384-dim) instead of a larger 1536-dim API model?** It runs locally inside the container with zero per-token API cost, has a small ~133 MB footprint, and uses 4x less vector storage than 1536-dim models—keeping all 259 chunks at 1.18 MB of vector quota (1.62 MB total storage) well within Azure AI Search's 50 MB Free Tier.

## Consequences
- Very large tables can exceed the 1000-character soft chunk limit because tables are kept intact.
- If Milestone 4 evaluations show Retrieval Recall@5 below 85%, we will revisit chunk size/overlap, header-repeating row splits for oversized tables, or test a larger BGE embedding model (`bge-base-en-v1.5`).