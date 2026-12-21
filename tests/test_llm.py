from io import BytesIO
from pathlib import Path

from PIL import Image

from app.llm import prepare_provider_image


def test_provider_image_is_bounded_jpeg_and_original_is_unchanged(tmp_path: Path):
    source = tmp_path / "source.png"
    Image.new("RGBA", (3000, 1500), (10, 20, 30, 100)).save(source)
    original = source.read_bytes()
    payload, mime = prepare_provider_image(source)
    assert mime == "image/jpeg"
    assert len(payload) <= 4_000_000
    assert source.read_bytes() == original
    with Image.open(BytesIO(payload)) as image:
        assert image.format == "JPEG"
        assert image.size == (2048, 1024)
        pixel = image.getpixel((0, 0))
        assert all(channel > 100 for channel in pixel)
