"""Validation and safety checks for uploaded source files."""
from io import BytesIO

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from PIL import Image, UnidentifiedImageError

ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".bmp", ".png", ".svg"}
MAX_UPLOAD_BYTES = 20_000_000
MAX_IMAGE_PIXELS = 50_000_000
EXPECTED_IMAGE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP", ".png": "PNG"}


def validate_upload(raw: bytes, suffix: str) -> str | None:
    """Return a safe error message, or None when the uploaded file is parseable."""
    if suffix == ".svg":
        try:
            source = raw.decode("utf-8-sig")
            ElementTree.fromstring(source)
        except (UnicodeDecodeError, ElementTree.ParseError, DefusedXmlException, ValueError):
            return "The SVG must be well-formed UTF-8 XML and must not contain unsafe XML constructs."
        return None

    if suffix not in EXPECTED_IMAGE_FORMATS:
        return "Unsupported file extension."

    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format != EXPECTED_IMAGE_FORMATS[suffix]:
                return "The file extension does not match the image's actual format."
            if image.width * image.height > MAX_IMAGE_PIXELS:
                return "The image dimensions exceed the 50-megapixel safety limit."
            image.verify()
    except Image.DecompressionBombError:
        return "The image dimensions exceed the 50-megapixel safety limit."
    except (UnidentifiedImageError, OSError, ValueError):
        return "The file does not contain a readable JPG, BMP, or PNG image."
    return None
