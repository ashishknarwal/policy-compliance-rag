"""Parse Markdown and PDF policy documents into structured pages and metadata."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pdfplumber
import yaml
from pdfplumber.page import Page

from src.ingestion.models import ParsedDocument, ParsedPage, PolicyMetadata

_POLICY_ID_PATTERN = r"[A-Z]{3}-[A-Z0-9]{2,}-\d+"
_POLICY_ID_RE = re.compile(rf"\b({_POLICY_ID_PATTERN})\b")
_FILENAME_RE = re.compile(
    rf"^(?P<policy_id>{_POLICY_ID_PATTERN})_v(?P<version>\d+(?:[-.]\d+)*)_",
    re.IGNORECASE,
)
_FILENAME_VERSION_RE = re.compile(r"_v(?P<version>\d+(?:[-.]\d+)*)(?:_|$)", re.IGNORECASE)
_HEADER_VERSION_RE = re.compile(r"\bv(?P<version>\d+(?:\.\d+)*)\b", re.IGNORECASE)
_STATUS_RE = re.compile(r"\b(active|superseded)\b", re.IGNORECASE)
_SUPERSEDED_RE = re.compile(r"\bsuperseded\b", re.IGNORECASE)
_PAGE_BREAK_RE = re.compile(
    r"\f|<!--\s*page[\s-]*break\s*-->|"
    r"^[ \t]*<div[^>]*page-break-after\s*:\s*always[^>]*>\s*</div>[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)")
_MARKDOWN_H1_RE = re.compile(r"^#\s+(.+?)(?:\s+#+)?\s*$")

_DOC_CONTROL_KEYS = frozenset({"document id", "version", "status", "effective date"})
_PDF_WATERMARK_MIN_SIZE = 28.0
_PDF_MARGIN_HEIGHT = 50.0


@dataclass(frozen=True, slots=True)
class _PdfTableData:
    bbox: tuple[float, float, float, float]
    rows: list[list[str | None]]
    markdown: str


@dataclass(frozen=True, slots=True)
class _PdfTextLine:
    top: float
    bottom: float
    text: str
    level: int | None


def parse_document(path: str | Path) -> ParsedDocument:
    """Parse a Markdown or PDF policy file based on its extension."""
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".md":
        return parse_markdown(file_path)
    if suffix == ".pdf":
        return parse_pdf(file_path)
    raise ValueError(f"Unsupported file type: {file_path.suffix!r}")


def parse_markdown(path: Path) -> ParsedDocument:
    """Parse a UTF-8 Markdown policy with YAML frontmatter and Markdown tables."""
    text = path.read_text(encoding="utf-8")
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    frontmatter, body = _split_frontmatter(text)
    control = _extract_markdown_control_fields(body)

    metadata = _build_metadata(
        source=path,
        policy_id=frontmatter.get("document_id") or control.get("document id"),
        title=frontmatter.get("title") or _first_markdown_heading(body),
        version=frontmatter.get("version") or control.get("version"),
        effective_date=frontmatter.get("effective_date") or control.get("effective date"),
        status=frontmatter.get("status") or control.get("status"),
    )
    return ParsedDocument(metadata=metadata, pages=_split_markdown_pages(body))


def parse_pdf(path: Path) -> ParsedDocument:
    """Parse a PDF policy, keeping tables atomic and suppressing table text duplicates."""
    with pdfplumber.open(path) as pdf:
        if not pdf.pages:
            raise ValueError(f"PDF contains no pages: {path}")

        tables_by_page: list[list[_PdfTableData]] = []
        for page in pdf.pages:
            page_tables: list[_PdfTableData] = []
            for table in page.find_tables():
                rows = table.extract() or []
                page_tables.append(
                    _PdfTableData(
                        bbox=tuple(table.bbox),
                        rows=rows,
                        markdown=_rows_to_markdown_table(rows),
                    )
                )
            tables_by_page.append(page_tables)

        body_font_size = _dominant_body_font_size(pdf.pages, tables_by_page)
        first_page = pdf.pages[0]
        doc_control = _find_document_control(tables_by_page)
        header_fields = _parse_pdf_header(_extract_page_header(first_page))
        title = _extract_pdf_title(first_page, body_font_size)

        metadata = _build_metadata(
            source=path,
            policy_id=doc_control.get("document id") or header_fields.get("policy_id"),
            title=title,
            version=doc_control.get("version") or header_fields.get("version"),
            effective_date=doc_control.get("effective date"),
            status=doc_control.get("status") or header_fields.get("status"),
        )

        pages: list[ParsedPage] = []
        for page_number, (page, page_tables) in enumerate(
            zip(pdf.pages, tables_by_page, strict=True),
            start=1,
        ):
            pages.append(
                ParsedPage(
                    page_number=page_number,
                    text=_render_pdf_page(page, page_tables, body_font_size),
                )
            )

    return ParsedDocument(metadata=metadata, pages=pages)


def _split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text

    end_index: int | None = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end_index = index
            break

    if end_index is None:
        raise ValueError("Unterminated YAML frontmatter")

    yaml_text = "\n".join(lines[1:end_index])
    try:
        loaded = yaml.safe_load(yaml_text) or {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML frontmatter: {exc}") from exc

    if not isinstance(loaded, dict):
        raise TypeError("YAML frontmatter must be a mapping")

    body = "\n".join(lines[end_index + 1 :])
    return loaded, body


def _first_markdown_heading(body: str) -> str:
    for line in body.splitlines():
        match = _MARKDOWN_H1_RE.match(line.strip())
        if match:
            return match.group(1).strip()
    return ""


def _extract_markdown_control_fields(body: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in body.splitlines():
        stripped = line.strip()
        if "|" not in stripped:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 2:
            continue
        key = _normalize_key(_strip_markdown_inline(cells[0]))
        if key in _DOC_CONTROL_KEYS:
            fields[key] = _strip_markdown_inline(cells[1])
    return fields


def _strip_markdown_inline(value: str) -> str:
    return re.sub(r"[`*]", "", value).strip()


def _split_markdown_pages(body: str) -> list[ParsedPage]:
    stripped = body.strip()
    if not stripped:
        return [ParsedPage(page_number=1, text="")]

    raw_pages = _PAGE_BREAK_RE.split(stripped)
    pages: list[ParsedPage] = []
    for page_number, raw_page in enumerate(raw_pages, start=1):
        cleaned = "\n".join(line.rstrip() for line in raw_page.split("\n")).strip()
        pages.append(ParsedPage(page_number=page_number, text=cleaned))
    return pages


def _dominant_body_font_size(
    pages: list[Page],
    tables_by_page: list[list[_PdfTableData]],
) -> float:
    sizes: Counter[float] = Counter()
    for page, page_tables in zip(pages, tables_by_page, strict=True):
        bboxes = [table.bbox for table in page_tables]
        for char in page.chars:
            if not str(char.get("text", "")).strip():
                continue
            size = round(float(char["size"]), 1)
            if size > _PDF_WATERMARK_MIN_SIZE:
                continue
            top = float(char["top"])
            bottom = float(char["bottom"])
            if top < _PDF_MARGIN_HEIGHT or bottom > page.height - _PDF_MARGIN_HEIGHT:
                continue
            center_x = (float(char["x0"]) + float(char["x1"])) / 2
            center_y = (top + bottom) / 2
            if any(_point_in_bbox(center_x, center_y, bbox) for bbox in bboxes):
                continue
            sizes[size] += 1
    if not sizes:
        return 11.0
    return sizes.most_common(1)[0][0]


def _find_document_control(tables_by_page: list[list[_PdfTableData]]) -> dict[str, str]:
    for page_tables in tables_by_page:
        for table in page_tables:
            fields: dict[str, str] = {}
            for row in table.rows:
                if len(row) < 2:
                    continue
                key = _normalize_key(_clean_cell(row[0]))
                if key in _DOC_CONTROL_KEYS:
                    fields[key] = _clean_cell(row[1])
            if "document id" in fields and "effective date" in fields:
                return fields
    return {}


def _extract_page_header(page: Page) -> str:
    header = page.crop((0, 0, page.width, _PDF_MARGIN_HEIGHT)).extract_text() or ""
    return " ".join(header.split())


def _parse_pdf_header(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    policy_match = _POLICY_ID_RE.search(text)
    if policy_match:
        fields["policy_id"] = policy_match.group(1).upper()
    version_match = _HEADER_VERSION_RE.search(text)
    if version_match:
        fields["version"] = version_match.group("version")
    status_match = _STATUS_RE.search(text)
    if status_match:
        fields["status"] = status_match.group(1).capitalize()
    return fields


def _extract_pdf_title(page: Page, body_font_size: float) -> str:
    raw_lines = page.extract_text_lines(return_chars=True, strip=True)
    size_cap = max(_PDF_WATERMARK_MIN_SIZE, body_font_size * 2.5)
    sizes: list[float] = []
    for line in raw_lines:
        for char in line["chars"]:
            if str(char.get("text", "")).strip():
                size = float(char["size"])
                if size <= size_cap:
                    sizes.append(size)
    if not sizes:
        return ""

    largest = max(sizes)
    if largest < body_font_size * 1.3:
        return ""

    title_parts: list[str] = []
    for line in raw_lines:
        line_sizes = [
            float(char["size"])
            for char in line["chars"]
            if str(char.get("text", "")).strip()
        ]
        if line_sizes and abs(max(line_sizes) - largest) <= 0.5:
            text = str(line.get("text", "")).strip()
            if text:
                title_parts.append(text)
    return _join_wrapped_lines(title_parts)


def _render_pdf_page(
    page: Page,
    page_tables: list[_PdfTableData],
    body_font_size: float,
) -> str:
    watermark_threshold = max(_PDF_WATERMARK_MIN_SIZE, body_font_size * 2.5)
    furniture_size_limit = body_font_size * 0.9
    bboxes = [table.bbox for table in page_tables]

    def keep_object(obj: dict[str, Any]) -> bool:
        if obj.get("object_type") != "char":
            return True
        size = float(obj["size"])
        if size > watermark_threshold:
            return False
        top = float(obj["top"])
        bottom = float(obj["bottom"])
        if size <= furniture_size_limit and (
            top < _PDF_MARGIN_HEIGHT or bottom > page.height - _PDF_MARGIN_HEIGHT
        ):
            return False
        center_x = (float(obj["x0"]) + float(obj["x1"])) / 2
        center_y = (top + bottom) / 2
        return not any(_point_in_bbox(center_x, center_y, bbox) for bbox in bboxes)

    filtered_page = page.filter(keep_object)
    lines = _extract_pdf_lines(filtered_page, body_font_size)

    items: list[tuple[float, str, Any]] = [
        (line.top, "text", line) for line in lines
    ]
    for table in page_tables:
        if table.markdown:
            items.append((table.bbox[1], "table", table.markdown))
    items.sort(key=lambda item: item[0])

    blocks: list[str] = []
    paragraph_lines: list[str] = []
    previous_bottom: float | None = None
    paragraph_gap = body_font_size * 0.6

    def flush_paragraph() -> None:
        nonlocal paragraph_lines, previous_bottom
        if paragraph_lines:
            blocks.append(_join_wrapped_lines(paragraph_lines))
            paragraph_lines = []
        previous_bottom = None

    for _, kind, value in items:
        if kind == "table":
            flush_paragraph()
            blocks.append(value)
            continue

        line: _PdfTextLine = value
        if line.level is not None:
            flush_paragraph()
            blocks.append(f"{'#' * line.level} {line.text}")
            continue

        if (
            paragraph_lines
            and previous_bottom is not None
            and (
                line.top - previous_bottom > paragraph_gap
                or _LIST_ITEM_RE.match(line.text)
            )
        ):
            flush_paragraph()

        paragraph_lines.append(line.text)
        previous_bottom = line.bottom

    flush_paragraph()
    return "\n\n".join(blocks).strip()


def _extract_pdf_lines(page: Page, body_font_size: float) -> list[_PdfTextLine]:
    raw_lines = page.extract_text_lines(return_chars=True, strip=True)
    parsed_lines: list[_PdfTextLine] = []
    small_top_text_limit = page.height * 0.2
    for line in raw_lines:
        text = str(line.get("text", "")).strip()
        if not text:
            continue
        char_sizes = [
            float(char["size"])
            for char in line["chars"]
            if str(char.get("text", "")).strip()
        ]
        if (
            float(line["top"]) < small_top_text_limit
            and char_sizes
            and max(char_sizes) < body_font_size * 0.95
        ):
            continue
        parsed_lines.append(
            _PdfTextLine(
                top=float(line["top"]),
                bottom=float(line["bottom"]),
                text=text,
                level=_pdf_heading_level(line, body_font_size),
            )
        )
    parsed_lines.sort(key=lambda item: item.top)
    return _merge_wrapped_headings(parsed_lines, body_font_size)


def _merge_wrapped_headings(
    lines: list[_PdfTextLine],
    body_font_size: float,
) -> list[_PdfTextLine]:
    merged: list[_PdfTextLine] = []
    max_gap = body_font_size * 0.8
    for line in lines:
        if (
            line.level is not None
            and merged
            and merged[-1].level == line.level
            and line.top - merged[-1].bottom <= max_gap
        ):
            previous = merged[-1]
            separator = (
                ""
                if previous.text.endswith("-") and line.text[:1].isalpha()
                else " "
            )
            merged[-1] = _PdfTextLine(
                top=previous.top,
                bottom=line.bottom,
                text=f"{previous.text}{separator}{line.text}",
                level=previous.level,
            )
        else:
            merged.append(line)
    return merged


def _pdf_heading_level(line: dict[str, Any], body_font_size: float) -> int | None:
    chars = [
        char for char in line["chars"] if str(char.get("text", "")).strip()
    ]
    if not chars:
        return None

    max_size = max(float(char["size"]) for char in chars)
    bold_count = sum(
        1 for char in chars if _is_bold_font(str(char.get("fontname", "")))
    )
    if bold_count / len(chars) < 0.8:
        return None

    if max_size >= body_font_size * 1.6:
        return 1
    if max_size >= body_font_size * 1.2:
        return 2
    if max_size >= body_font_size * 1.06:
        return 3
    return None


def _is_bold_font(fontname: str) -> bool:
    lowered = fontname.lower()
    return any(
        marker in lowered for marker in ("bold", "semibold", "black", "heavy")
    )


def _join_wrapped_lines(lines: list[str]) -> str:
    if not lines:
        return ""
    joined = lines[0]
    for line in lines[1:]:
        if joined.endswith("-") and line[:1].isalpha():
            joined = f"{joined}{line}"
        else:
            joined = f"{joined} {line}"
    return re.sub(r"[ \t]+", " ", joined).strip()


def _point_in_bbox(
    x: float,
    y: float,
    bbox: tuple[float, float, float, float],
) -> bool:
    x0, top, x1, bottom = bbox
    return x0 - 1.0 <= x <= x1 + 1.0 and top - 1.0 <= y <= bottom + 1.0


def _rows_to_markdown_table(rows: list[list[str | None]]) -> str:
    cleaned_rows = [[_clean_cell(cell) for cell in row] for row in rows]
    cleaned_rows = [row for row in cleaned_rows if any(row)]
    if not cleaned_rows:
        return ""

    width = max(len(row) for row in cleaned_rows)
    if width == 0:
        return ""

    padded_rows = [row + [""] * (width - len(row)) for row in cleaned_rows]
    escaped_rows = [
        [cell.replace("|", "\\|") for cell in row] for row in padded_rows
    ]
    header = "| " + " | ".join(escaped_rows[0]) + " |"
    separator = "| " + " | ".join(["---"] * width) + " |"
    body_rows = [
        "| " + " | ".join(row) + " |" for row in escaped_rows[1:]
    ]
    return "\n".join([header, separator, *body_rows])


def _build_metadata(
    *,
    source: Path,
    policy_id: object | None,
    title: object | None,
    version: object | None,
    effective_date: object | None,
    status: object | None,
) -> PolicyMetadata:
    fallback = _metadata_from_filename(source)
    resolved_policy_id = _clean_cell(policy_id) or fallback["policy_id"]
    resolved_title = _clean_cell(title) or fallback["title"]
    resolved_version = _normalize_version(version) or fallback["version"]
    resolved_effective_date = _to_iso_date(effective_date)
    resolved_status = _clean_cell(status) or fallback["status"]

    if resolved_policy_id:
        title_prefix_re = re.compile(
            rf"^{re.escape(resolved_policy_id)}\s*[—–-]\s*",
            re.IGNORECASE,
        )
        stripped_title = title_prefix_re.sub("", resolved_title, count=1).strip()
        resolved_title = stripped_title or fallback["title"]

    return PolicyMetadata(
        policy_id=resolved_policy_id,
        title=resolved_title,
        version=resolved_version,
        effective_date=resolved_effective_date,
        is_active=_is_active(resolved_status, source.name),
        source_file=source.name,
    )


def _metadata_from_filename(path: Path) -> dict[str, str]:
    match = _FILENAME_RE.match(path.stem)
    if match:
        policy_id = match.group("policy_id").upper()
        version = match.group("version").replace("-", ".")
        remainder = path.stem[match.end() :]
    else:
        id_match = _POLICY_ID_RE.search(path.stem)
        policy_id = (
            id_match.group(1).upper()
            if id_match
            else path.stem.split("_", maxsplit=1)[0]
        )
        version_match = _FILENAME_VERSION_RE.search(path.stem)
        version = (
            version_match.group("version").replace("-", ".")
            if version_match
            else ""
        )
        if version_match:
            remainder = path.stem[version_match.end() :]
        else:
            remainder = path.stem

    title = " ".join(
        part for part in re.split(r"[_-]+", remainder) if part
    ).strip()
    status = "Superseded" if "SUPERSEDED" in path.name.upper() else ""
    return {
        "policy_id": policy_id,
        "title": title or path.stem,
        "version": version,
        "status": status,
    }


def _normalize_version(value: object | None) -> str:
    if value is None:
        return ""
    text = _clean_cell(value)
    match = re.search(r"\d+(?:\.\d+)*", text)
    return match.group(0) if match else text


def _to_iso_date(value: object | None) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()

    text = _clean_cell(value)
    if not text:
        return ""
    for date_format in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(text, date_format).date().isoformat()
        except ValueError:
            continue
    return text


def _is_active(status: str, source_filename: str) -> bool:
    if "SUPERSEDED" in source_filename.upper():
        return False
    return _SUPERSEDED_RE.search(status) is None


def _normalize_key(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def _clean_cell(value: object | None) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()
