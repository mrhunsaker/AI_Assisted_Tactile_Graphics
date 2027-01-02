from io import BytesIO

import pytest
from PIL import Image

from app.input_formats import InputFormatError, decode_input_pages


def raster_bytes(frames, fmt):
    output = BytesIO()
    frames[0].save(output, format=fmt, save_all=len(frames) > 1,
                   append_images=frames[1:], duration=100, loop=0)
    return output.getvalue()


def test_webp_single_page_is_normalized_to_png():
    raw = raster_bytes([Image.new("RGB", (20, 10), "white")], "WEBP")
    pages = decode_input_pages(raw, "figure.webp")
    assert len(pages) == 1
    assert pages[0].name == "figure-page-001.png"
    with Image.open(BytesIO(pages[0].png_bytes)) as image:
        assert image.format == "PNG"
        assert image.size == (20, 10)


def test_multipage_tiff_preserves_page_order_and_dimensions():
    frames = [Image.new("RGB", (12, 10), color) for color in ("red", "blue")]
    pages = decode_input_pages(raster_bytes(frames, "TIFF"), "atlas.tiff")
    assert [page.index for page in pages] == [0, 1]
    assert [page.name for page in pages] == ["atlas-page-001.png", "atlas-page-002.png"]
    with Image.open(BytesIO(pages[1].png_bytes)) as image:
        assert image.getpixel((0, 0)) == (0, 0, 255)


def test_extension_content_mismatch_is_rejected():
    raw = raster_bytes([Image.new("RGB", (5, 5))], "PNG")
    with pytest.raises(InputFormatError, match="extension does not match"):
        decode_input_pages(raw, "not-a-jpeg.jpg")


def test_unsupported_and_empty_documents_are_rejected():
    with pytest.raises(InputFormatError, match="Unsupported"):
        decode_input_pages(b"x", "source.gif")
    with pytest.raises(InputFormatError, match="empty"):
        decode_input_pages(b"", "source.webp")


def test_pdf_reports_optional_dependency_when_unavailable(monkeypatch):
    # PDF decoding is exercised in the optional-dependency CI job.
    import builtins
    original = builtins.__import__

    def without_pdfium(name, *args, **kwargs):
        if name == "pypdfium2":
            raise ImportError("not installed")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_pdfium)
    with pytest.raises(InputFormatError, match="pypdfium2"):
        decode_input_pages(b"%PDF-1.7", "document.pdf")



def test_batch_processing_preserves_order_settings_and_isolates_page_failures():
    from app.input_formats import process_batch

    frames = [Image.new("RGB", (8, 8), color) for color in ("red", "blue")]
    raw = raster_bytes(frames, "TIFF")

    def processor(page, settings):
        if page.index == 0:
            raise RuntimeError("simulated page failure")
        return (page.index, settings.get("scale"))

    results = process_batch(
        [("two-pages.tiff", raw)], processor,
        page_settings={0: {"scale": 1}, 1: {"scale": 2}},
    )
    assert [item.page_index for item in results] == [0, 1]
    assert "simulated page failure" in results[0].error
    assert results[1].result == (1, 2)
    assert results[1].settings == {"scale": 2}


def test_batch_rejects_empty_and_excessive_document_lists():
    from app.input_formats import process_batch

    with pytest.raises(InputFormatError, match="at least one"):
        process_batch([], lambda page, settings: None)
    with pytest.raises(InputFormatError, match="at most 50"):
        process_batch([("bad.png", b"x")] * 51, lambda page, settings: None)


def test_pdf_single_page_renders_when_pdfium_is_installed(tmp_path):
    pdfium = pytest.importorskip("pypdfium2")
    document = pdfium.PdfDocument.new()
    document.new_page(width=72, height=72)
    path = tmp_path / "one-page.pdf"
    document.save(str(path))
    document.close()

    pages = decode_input_pages(path.read_bytes(), path.name)
    assert len(pages) == 1
    assert pages[0].name == "one-page-page-001.png"
    with Image.open(BytesIO(pages[0].png_bytes)) as image:
        assert image.format == "PNG"
        assert image.size == (150, 150)
