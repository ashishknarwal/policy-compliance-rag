"""Chunk parsed policy documents with headings, tables, and overlap preserved."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

from src.ingestion.models import ParsedDocument, PolicyChunk, PolicyMetadata
from src.ingestion.parser import parse_document

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_TABLE_SEPARATOR_CELL_RE = re.compile(r":?-{3,}:?")
_SENTENCE_BREAK_RE = re.compile(r"[.!?](?=\s)")
_WHITESPACE_BREAK_RE = re.compile(r"\s+")
_SAFE_ID_CHARS_RE = re.compile(r"[^A-Za-z0-9_-]+")


@dataclass(frozen=True, slots=True)
class _Block:
    text: str
    is_table: bool = False


def chunk_document(
    doc: ParsedDocument,
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> list[PolicyChunk]:
    """Split a parsed document into deterministic, metadata-rich chunks."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0:
        raise ValueError("chunk_overlap must be non-negative")
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be less than chunk_size")

    chunks: list[PolicyChunk] = []
    active_heading: str | None = None

    for page in doc.pages:
        sections, active_heading = _parse_page_sections(
            page.text,
            active_heading,
        )
        for section_heading, blocks in sections:
            if not blocks:
                continue
            chunks.extend(
                _pack_blocks(
                    blocks,
                    metadata=doc.metadata,
                    page_number=page.page_number,
                    section_heading=section_heading,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    start_index=len(chunks),
                )
            )

    return chunks


def _parse_page_sections(
    text: str,
    initial_heading: str | None,
) -> tuple[list[tuple[str | None, list[_Block]]], str | None]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections: list[tuple[str | None, list[_Block]]] = []
    current_heading = initial_heading
    current_blocks: list[_Block] = []
    paragraph_lines: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph_lines
        if paragraph_lines:
            block_text = "\n".join(paragraph_lines).strip()
            if block_text:
                current_blocks.append(_Block(text=block_text))
            paragraph_lines = []

    index = 0
    while index < len(lines):
        line = lines[index]
        heading_match = _HEADING_RE.match(line.strip())
        if heading_match:
            flush_paragraph()
            if current_blocks:
                sections.append((current_heading, current_blocks))
                current_blocks = []
            current_heading = heading_match.group(2).strip()
            index += 1
            continue

        if not line.strip():
            flush_paragraph()
            index += 1
            continue

        if _is_table_start(lines, index):
            flush_paragraph()
            table_lines = [lines[index].rstrip(), lines[index + 1].rstrip()]
            index += 2
            while index < len(lines):
                candidate = lines[index]
                if (
                    not candidate.strip()
                    or "|" not in candidate
                    or _HEADING_RE.match(candidate.strip())
                ):
                    break
                table_lines.append(candidate.rstrip())
                index += 1
            current_blocks.append(
                _Block(text="\n".join(table_lines), is_table=True)
            )
            continue

        paragraph_lines.append(line.rstrip())
        index += 1

    flush_paragraph()
    if current_blocks:
        sections.append((current_heading, current_blocks))
    return sections, current_heading


def _is_table_start(lines: list[str], index: int) -> bool:
    if "|" not in lines[index] or index + 1 >= len(lines):
        return False
    return _is_table_separator(lines[index + 1])


def _is_table_separator(line: str) -> bool:
    stripped = line.strip()
    if "|" not in stripped:
        return False
    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
    return bool(cells) and all(
        _TABLE_SEPARATOR_CELL_RE.fullmatch(cell) for cell in cells
    )


def _pack_blocks(
    blocks: list[_Block],
    *,
    metadata: PolicyMetadata,
    page_number: int,
    section_heading: str | None,
    chunk_size: int,
    chunk_overlap: int,
    start_index: int,
) -> list[PolicyChunk]:
    prefix = _format_prefix(metadata, section_heading)
    budget = chunk_size - len(prefix) - 2
    if budget <= 0:
        raise ValueError(
            f"chunk_size {chunk_size} is too small for chunk header {prefix!r}"
        )

    chunks: list[PolicyChunk] = []
    current_parts: list[tuple[str, bool]] = []
    current_body_len = 0
    next_overlap = ""

    def flush_current() -> None:
        nonlocal current_parts, current_body_len, next_overlap
        if not current_parts:
            return

        body = "\n\n".join(part for part, _ in current_parts)
        chunk_index = start_index + len(chunks)
        chunks.append(
            PolicyChunk(
                id=_build_chunk_id(
                    metadata.policy_id,
                    metadata.version,
                    page_number,
                    chunk_index,
                ),
                content=f"{prefix}\n\n{body}",
                policy_id=metadata.policy_id,
                version=metadata.version,
                effective_date=metadata.effective_date,
                is_active=metadata.is_active,
                page_number=page_number,
                section_heading=section_heading,
                chunk_index=chunk_index,
            )
        )
        last_text, last_is_table = current_parts[-1]
        next_overlap = (
            "" if last_is_table else _overlap_tail(last_text, chunk_overlap)
        )
        current_parts = []
        current_body_len = 0

    def start_with_unit(unit: _Block) -> None:
        nonlocal current_parts, current_body_len, next_overlap
        if unit.is_table:
            current_parts = [(unit.text, True)]
            current_body_len = len(unit.text)
            next_overlap = ""
            return

        available_for_overlap = budget - len(unit.text) - 2
        overlap = (
            _overlap_tail(next_overlap, available_for_overlap)
            if next_overlap and available_for_overlap > 0
            else ""
        )
        if overlap:
            current_parts = [
                (overlap, False),
                (unit.text, False),
            ]
            current_body_len = len(overlap) + 2 + len(unit.text)
        else:
            current_parts = [(unit.text, False)]
            current_body_len = len(unit.text)
        next_overlap = ""

    for block in blocks:
        if block.is_table or len(block.text) <= budget:
            units = [block]
        else:
            units = [
                _Block(text=piece)
                for piece in _split_long_text(block.text, budget)
            ]

        for unit in units:
            if not unit.text:
                continue

            if not current_parts:
                start_with_unit(unit)
                continue

            added_length = 2 + len(unit.text)
            if current_body_len + added_length <= budget:
                current_parts.append((unit.text, unit.is_table))
                current_body_len += added_length
                continue

            flush_current()
            start_with_unit(unit)

    flush_current()
    return chunks


def _split_long_text(text: str, max_length: int) -> list[str]:
    stripped = text.strip()
    if not stripped:
        return []
    if len(stripped) <= max_length:
        return [stripped]

    pieces: list[str] = []
    start = 0
    total_length = len(stripped)

    while start < total_length:
        limit = min(start + max_length, total_length)
        if limit == total_length:
            piece = stripped[start:limit].strip()
            if piece:
                pieces.append(piece)
            break

        minimum_end = start + max(1, max_length // 2)
        end = _find_text_break(stripped, start, limit, minimum_end)
        piece = stripped[start:end].strip()
        if piece:
            pieces.append(piece)
        start = end
        while start < total_length and stripped[start].isspace():
            start += 1

    return pieces


def _find_text_break(text: str, start: int, limit: int, minimum_end: int) -> int:
    window = text[start:limit]

    sentence_ends = [
        start + match.end()
        for match in _SENTENCE_BREAK_RE.finditer(window)
        if start + match.end() >= minimum_end
    ]
    if sentence_ends:
        return sentence_ends[-1]

    whitespace_starts = [
        start + match.start()
        for match in _WHITESPACE_BREAK_RE.finditer(window)
        if start + match.start() >= minimum_end
    ]
    if whitespace_starts:
        return whitespace_starts[-1]

    any_whitespace = [
        start + match.start() for match in _WHITESPACE_BREAK_RE.finditer(window)
    ]
    if any_whitespace:
        return any_whitespace[-1]

    return limit


def _overlap_tail(text: str, max_chars: int) -> str:
    stripped = text.strip()
    if max_chars <= 0 or not stripped:
        return ""
    if len(stripped) <= max_chars:
        return stripped

    start = len(stripped) - max_chars
    tail = stripped[start:]
    if (
        start > 0
        and not stripped[start - 1].isspace()
        and not tail[:1].isspace()
    ):
        whitespace_match = _WHITESPACE_BREAK_RE.search(tail)
        if whitespace_match is None:
            return ""
        tail = tail[whitespace_match.end() :]
    return tail.strip()


def _format_prefix(
    metadata: PolicyMetadata,
    section_heading: str | None,
) -> str:
    version = _display_version(metadata.version)
    section = section_heading or "General"
    return f"[{metadata.policy_id} {version} | Section: {section}]"


def _display_version(version: str) -> str:
    cleaned = version.strip()
    if not cleaned:
        return "v0"
    if cleaned.lower().startswith("v"):
        return cleaned
    return f"v{cleaned}"


def _version_id_token(version: str) -> str:
    cleaned = version.strip()
    if cleaned.lower().startswith("v"):
        cleaned = cleaned[1:]
    token = _safe_id_part(cleaned)
    return f"v{token}" if token else "v0"


def _safe_id_part(value: str) -> str:
    return _SAFE_ID_CHARS_RE.sub("-", value.strip()).strip("-")


def _build_chunk_id(
    policy_id: str,
    version: str,
    page_number: int,
    chunk_index: int,
) -> str:
    policy_token = _safe_id_part(policy_id) or "policy"
    version_token = _version_id_token(version)
    return f"{policy_token}_{version_token}_p{page_number}_c{chunk_index}"


def main() -> None:
    """Parse and chunk a file, printing metadata and the first two chunks."""
    argument_parser = argparse.ArgumentParser(
        description="Parse and chunk a Markdown or PDF policy document."
    )
    argument_parser.add_argument(
        "path",
        type=Path,
        help="Path to a Markdown (.md) or PDF (.pdf) policy file",
    )
    args = argument_parser.parse_args()

    document = parse_document(args.path)
    chunks = chunk_document(document)

    print("Metadata:")
    print(
        json.dumps(
            document.metadata.model_dump(),
            indent=2,
            ensure_ascii=False,
        )
    )
    print(f"\nChunk count: {len(chunks)}")
    for chunk in chunks[:2]:
        print(
            f"\n--- Chunk {chunk.chunk_index} | id={chunk.id} | "
            f"page={chunk.page_number} | section={chunk.section_heading!r} ---"
        )
        print(chunk.content)


if __name__ == "__main__":
    main()
