"""Bounded batch document expansion and per-page workflow records."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.input_formats import InputFormatError, InputPage, decode_input_pages

MAX_BATCH_DOCUMENTS = 50
MAX_BATCH_PAGES = 500
MAX_BATCH_SOURCE_BYTES = 250_000_000
MAX_BATCH_TOTAL_PIXELS = 80_000_000
MAX_BATCH_FILENAME_LENGTH = 255


@dataclass
class BatchPage:
    """One ordered page in a batch, including durable settings and result metadata."""

    batch_index: int
    source_name: str
    page_index: int
    page_name: str
    png_bytes: bytes
    width: int
    height: int
    settings: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BatchDocumentError:
    """A document-level failure that does not prevent other documents from loading."""

    source_name: str
    error: str


@dataclass
class BatchExpansion:
    """Ordered successful pages and isolated source-document failures."""

    pages: list[BatchPage]
    errors: list[BatchDocumentError]


def expand_batch_documents(documents: list[tuple[str, bytes]]) -> BatchExpansion:
    """Expand supported documents while preserving order and enforcing input contracts.

    The batch has aggregate source-byte, page-count, and pixel-count bounds in
    addition to per-document decoder limits. Malformed document contents are
    isolated as document errors; malformed batch records are rejected before
    any document is decoded.
    """
    if not isinstance(documents, list) or not documents:
        raise InputFormatError("Select at least one document for batch processing.")
    if len(documents) > MAX_BATCH_DOCUMENTS:
        raise InputFormatError(f"A batch may contain at most {MAX_BATCH_DOCUMENTS} source documents.")

    for index, item in enumerate(documents, start=1):
        if not isinstance(item, tuple) or len(item) != 2:
            raise InputFormatError(
                f"Batch item {index} must be a (filename, bytes) pair."
            )
        source_name, raw = item
        if (
            not isinstance(source_name, str)
            or not source_name.strip()
            or len(source_name) > MAX_BATCH_FILENAME_LENGTH
            or any(ord(char) < 32 or ord(char) == 127 for char in source_name)
        ):
            raise InputFormatError(
                f"Batch item {index} must have a non-empty filename of at most "
                f"{MAX_BATCH_FILENAME_LENGTH} printable characters."
            )
        if not isinstance(raw, bytes):
            raise InputFormatError(
                f"Batch item {index} ({source_name!r}) must contain document bytes."
            )

    total_bytes = sum(len(raw) for _, raw in documents)
    if total_bytes > MAX_BATCH_SOURCE_BYTES:
        raise InputFormatError("The combined batch exceeds the 250 MB source-data limit.")

    pages: list[BatchPage] = []
    errors: list[BatchDocumentError] = []
    total_pixels = 0
    for source_name, raw in documents:
        try:
            decoded: list[InputPage] = decode_input_pages(raw, source_name)
        except (InputFormatError, TypeError) as exc:
            errors.append(BatchDocumentError(source_name, str(exc)))
            continue
        document_pixels = sum(page.width * page.height for page in decoded)
        if len(pages) + len(decoded) > MAX_BATCH_PAGES:
            errors.append(BatchDocumentError(
                source_name,
                f"Adding this document would exceed the {MAX_BATCH_PAGES}-page batch limit.",
            ))
            continue
        if total_pixels + document_pixels > MAX_BATCH_TOTAL_PIXELS:
            errors.append(BatchDocumentError(
                source_name,
                f"Adding this document would exceed the {MAX_BATCH_TOTAL_PIXELS:,}-pixel batch limit.",
            ))
            continue
        total_pixels += document_pixels
        for page in decoded:
            pages.append(BatchPage(
                batch_index=len(pages),
                source_name=source_name,
                page_index=page.index,
                page_name=page.name,
                png_bytes=page.png_bytes,
                width=page.width,
                height=page.height,
            ))
    return BatchExpansion(pages=pages, errors=errors)


def update_page_result(
    page: BatchPage | dict[str, Any],
    *,
    settings: dict[str, Any],
    svg: str | None,
    svg_valid: bool,
    iteration: int,
    provenance: dict[str, Any] | None,
    parity_clear: bool = True,
) -> None:
    """Replace the serializable result metadata for a page after editing/generation."""
    if not isinstance(settings, dict) or len(settings) > 100:
        raise ValueError("Batch page settings must be a bounded object.")
    if svg is not None and (not isinstance(svg, str) or len(svg.encode("utf-8")) > 50_000_000):
        raise ValueError("Batch page SVG must be UTF-8 text no larger than 50 MB.")
    if not isinstance(svg_valid, bool) or isinstance(iteration, bool) or not isinstance(iteration, int) or iteration < 0:
        raise ValueError("Batch page result status is invalid.")
    if provenance is not None and not isinstance(provenance, dict):
        raise ValueError("Batch page provenance must be an object.")
    if not isinstance(parity_clear, bool):
        raise TypeError("Batch page companion parity state must be a boolean.")
    result = {
        "svg": svg,
        "svg_valid": svg_valid,
        "iteration": iteration,
        "provenance": dict(provenance) if provenance else None,
        "parity_clear": parity_clear,
    }
    if isinstance(page, dict):
        page["settings"] = dict(settings)
        page["result"] = result
    else:
        page.settings = dict(settings)
        page.result = result
