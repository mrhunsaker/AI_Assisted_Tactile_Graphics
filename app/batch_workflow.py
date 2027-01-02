"""Bounded batch document expansion and per-page workflow records."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.input_formats import InputFormatError, InputPage, decode_input_pages

MAX_BATCH_DOCUMENTS = 50
MAX_BATCH_PAGES = 500
MAX_BATCH_SOURCE_BYTES = 250_000_000
MAX_BATCH_TOTAL_PIXELS = 80_000_000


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
    """Expand multiple supported documents while preserving document and page order.

    The batch has aggregate source-byte and page-count bounds in addition to the
    per-document decoder limits. A malformed document is recorded as an error;
    subsequent documents are still decoded.
    """
    if not isinstance(documents, list) or not documents:
        raise InputFormatError("Select at least one document for batch processing.")
    if len(documents) > MAX_BATCH_DOCUMENTS:
        raise InputFormatError(f"A batch may contain at most {MAX_BATCH_DOCUMENTS} source documents.")
    if any(not isinstance(item, tuple) or len(item) != 2 for item in documents):
        raise InputFormatError("Each batch document must be a (filename, bytes) pair.")
    total_bytes = sum(len(raw) for _, raw in documents if isinstance(raw, bytes))
    if total_bytes > MAX_BATCH_SOURCE_BYTES:
        raise InputFormatError("The combined batch exceeds the 250 MB source-data limit.")

    pages: list[BatchPage] = []
    errors: list[BatchDocumentError] = []
    total_pixels = 0
    for source_name, raw in documents:
        try:
            decoded: list[InputPage] = decode_input_pages(raw, source_name)
        except (InputFormatError, TypeError) as exc:
            errors.append(BatchDocumentError(str(source_name), str(exc)))
            continue
        document_pixels = sum(page.width * page.height for page in decoded)
        if len(pages) + len(decoded) > MAX_BATCH_PAGES:
            errors.append(BatchDocumentError(
                str(source_name),
                f"Adding this document would exceed the {MAX_BATCH_PAGES}-page batch limit.",
            ))
            continue
        if total_pixels + document_pixels > MAX_BATCH_TOTAL_PIXELS:
            errors.append(BatchDocumentError(
                str(source_name),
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
