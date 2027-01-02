"""Bounded decoding and page enumeration for raster and PDF inputs."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from math import ceil
from pathlib import Path

from PIL import Image, ImageSequence, UnidentifiedImageError

MAX_DOCUMENT_BYTES = 100_000_000
MAX_DOCUMENT_PAGES = 100
MAX_PAGE_PIXELS = 40_000_000
MAX_TOTAL_PIXELS = 80_000_000
PDF_DPI = 150
SUPPORTED_INPUT_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".pdf"}


class InputFormatError(ValueError):
    """Raised when a document cannot be decoded within configured safety bounds."""


@dataclass(frozen=True)
class InputPage:
    """A normalized page ready for the existing single-image pipeline."""

    index: int
    name: str
    png_bytes: bytes
    width: int
    height: int


def decode_input_pages(raw: bytes, filename: str) -> list[InputPage]:
    """Decode a supported input into bounded PNG pages, preserving source order.

    PDF support is optional and uses PyMuPDF when installed. Raster frames are
    decoded with Pillow. Every output page is RGB/RGBA-normalized and encoded
    independently; the source document is never modified.
    """
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_INPUT_SUFFIXES:
        raise InputFormatError(f"Unsupported input format: {suffix or '(no extension)'}.")
    if not isinstance(raw, bytes) or not raw:
        raise InputFormatError("The uploaded document is empty.")
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise InputFormatError("The document exceeds the 100 MB upload limit.")

    if suffix == ".pdf":
        return _decode_pdf(raw, Path(filename).name)
    return _decode_raster(raw, suffix, Path(filename).name)


def _check_page(width: int, height: int, total_pixels: int) -> int:
    pixels = width * height
    if width < 1 or height < 1 or pixels > MAX_PAGE_PIXELS:
        raise InputFormatError(
            f"Page dimensions ({width:,} × {height:,}) exceed the {MAX_PAGE_PIXELS:,}-pixel limit."
        )
    total_pixels += pixels
    if total_pixels > MAX_TOTAL_PIXELS:
        raise InputFormatError("The document exceeds the 200-megapixel total decoded-pixel limit.")
    return total_pixels


def _decode_raster(raw: bytes, suffix: str, filename: str) -> list[InputPage]:
    expected = {
        ".jpg": {"JPEG"}, ".jpeg": {"JPEG"}, ".png": {"PNG"},
        ".bmp": {"BMP"}, ".webp": {"WEBP"}, ".tif": {"TIFF"}, ".tiff": {"TIFF"},
    }[suffix]
    pages: list[InputPage] = []
    total_pixels = 0
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format not in expected:
                raise InputFormatError("The file extension does not match the document's actual format.")
            frame_count = getattr(source, "n_frames", 1)
            if frame_count < 1 or frame_count > MAX_DOCUMENT_PAGES:
                raise InputFormatError(f"Documents must contain between 1 and {MAX_DOCUMENT_PAGES} pages.")
            for index, frame in enumerate(ImageSequence.Iterator(source)):
                width, height = frame.size
                total_pixels = _check_page(width, height, total_pixels)
                frame.load()
                oriented = frame.copy()
                if oriented.mode in ("RGBA", "LA") or "transparency" in oriented.info:
                    rgba = oriented.convert("RGBA")
                    background = Image.new("RGBA", rgba.size, "white")
                    background.alpha_composite(rgba)
                    normalized = background.convert("RGB")
                else:
                    normalized = oriented.convert("RGB")
                output = BytesIO()
                normalized.save(output, format="PNG", optimize=True)
                pages.append(InputPage(index, f"{Path(filename).stem}-page-{index + 1:03d}.png",
                                       output.getvalue(), width, height))
    except InputFormatError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, EOFError) as exc:
        raise InputFormatError(f"The raster document could not be decoded: {exc}") from exc
    return pages


def _decode_pdf(raw: bytes, filename: str) -> list[InputPage]:
    try:
        import fitz
    except ImportError as exc:
        raise InputFormatError(
            "PDF input requires the optional PDF extra. Install it into the app environment, for example: uv pip install PyMuPDF"
        ) from exc

    pages: list[InputPage] = []
    total_pixels = 0
    try:
        with fitz.open(stream=raw, filetype="pdf") as document:
            if document.needs_pass:
                raise InputFormatError("Password-protected PDF files are not supported.")
            if document.is_repaired:
                raise InputFormatError("The PDF required repair and was rejected.")
            if document.page_count < 1 or document.page_count > MAX_DOCUMENT_PAGES:
                raise InputFormatError(f"PDFs must contain between 1 and {MAX_DOCUMENT_PAGES} pages.")
            scale = PDF_DPI / 72
            matrix = fitz.Matrix(scale, scale)
            for index, page in enumerate(document):
                rect = page.rect
                estimated_width = max(1, ceil(rect.width * scale))
                estimated_height = max(1, ceil(rect.height * scale))
                total_pixels = _check_page(estimated_width, estimated_height, total_pixels)
                pixmap = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False)
                actual_pixels = pixmap.width * pixmap.height
                estimated_pixels = estimated_width * estimated_height
                if actual_pixels > estimated_pixels:
                    total_pixels = _check_page(pixmap.width, pixmap.height, total_pixels - estimated_pixels)
                image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                output = BytesIO()
                image.save(output, format="PNG", optimize=True)
                pages.append(InputPage(index, f"{Path(filename).stem}-page-{index + 1:03d}.png",
                                       output.getvalue(), pixmap.width, pixmap.height))
    except InputFormatError:
        raise
    except Exception as exc:
        raise InputFormatError(f"The PDF could not be decoded safely: {type(exc).__name__}: {exc}") from exc
    return pages


@dataclass(frozen=True)
class BatchPageResult:
    """One page's batch-processing outcome."""

    source_name: str
    page_index: int
    settings: dict
    result: object | None
    error: str | None


def process_batch(
    documents: list[tuple[str, bytes]],
    processor,
    *,
    page_settings: dict[int, dict] | None = None,
) -> list[BatchPageResult]:
    """Run a caller-supplied page processor in stable document/page order."""
    if not isinstance(documents, list) or not documents:
        raise InputFormatError("Select at least one document for batch processing.")
    if len(documents) > 50:
        raise InputFormatError("A batch may contain at most 50 source documents.")
    settings_by_page = page_settings or {}
    results: list[BatchPageResult] = []
    for source_name, raw in documents:
        try:
            pages = decode_input_pages(raw, source_name)
        except InputFormatError as exc:
            results.append(BatchPageResult(source_name, -1, {}, None, str(exc)))
            continue
        for page in pages:
            settings = dict(settings_by_page.get(page.index, {}))
            try:
                value = processor(page, settings)
                results.append(BatchPageResult(source_name, page.index, settings, value, None))
            except Exception as exc:
                results.append(BatchPageResult(
                    source_name, page.index, settings, None,
                    f"{type(exc).__name__}: {exc}",
                ))
    return results
