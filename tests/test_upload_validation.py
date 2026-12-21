from io import BytesIO

from PIL import Image

from app.uploads import validate_upload


def image_bytes(image_format: str) -> bytes:
    output = BytesIO()
    Image.new("RGB", (8, 8), "white").save(output, format=image_format)
    return output.getvalue()


def test_valid_raster_uploads_match_their_file_extensions():
    for suffix, image_format in ((".jpg", "JPEG"), (".jpeg", "JPEG"), (".bmp", "BMP"), (".png", "PNG")):
        assert validate_upload(image_bytes(image_format), suffix) is None


def test_raster_extension_mismatch_is_rejected():
    assert "does not match" in validate_upload(image_bytes("PNG"), ".jpg")


def test_invalid_raster_data_is_rejected():
    assert "readable" in validate_upload(b"not an image", ".png")


def test_valid_utf8_svg_is_accepted():
    assert validate_upload(b'<svg xmlns="http://www.w3.org/2000/svg"/>', ".svg") is None


def test_malformed_svg_is_rejected():
    assert "well-formed" in validate_upload(b"<svg", ".svg")


def test_svg_entity_expansion_is_rejected():
    unsafe = b'<!DOCTYPE svg [<!ENTITY x "boom">]><svg>&x;</svg>'
    assert "unsafe XML" in validate_upload(unsafe, ".svg")


def test_decompression_bomb_is_rejected(monkeypatch):
    def raise_bomb(_source):
        raise Image.DecompressionBombError("pixel limit exceeded")

    monkeypatch.setattr(Image, "open", raise_bomb)
    assert "dimensions" in validate_upload(b"image bytes", ".png")



def test_utf16_svg_is_rejected_as_non_utf8_xml():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"/>'.encode("utf-16")
    assert "UTF-8 XML" in validate_upload(svg, ".svg")


def test_invalid_utf8_svg_is_rejected_cleanly():
    assert "UTF-8 XML" in validate_upload(b"<svg>\xff</svg>", ".svg")
