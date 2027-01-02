from io import BytesIO
from pathlib import Path

import pytest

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


def test_secondary_analysis_preview_is_bounded_before_provider_submission(tmp_path, monkeypatch):
    import asyncio
    import base64
    from types import SimpleNamespace

    from app import llm

    original = tmp_path / "source.png"
    preview = tmp_path / "preview.png"
    Image.new("RGB", (100, 50), "white").save(original)
    Image.effect_noise((1400, 1400), 100).convert("RGB").save(preview)

    captured = {}

    class FakeStream:
        def __aiter__(self):
            async def chunks():
                yield SimpleNamespace(choices=[])
                yield SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content='<svg xmlns="http://www.w3.org/2000/svg"/>'))]
                )
            return chunks()

    async def fake_acompletion(**kwargs):
        captured.update(kwargs)
        return FakeStream()

    async def progress(_message):
        return None

    monkeypatch.setattr(llm, "acompletion", fake_acompletion)
    asyncio.run(llm.generate_svg(
        guidance="guidance",
        original_path=original,
        original_name="source.png",
        previous_svg=None,
        instructions="",
        progress=progress,
        analysis_preview_path=preview,
    ))

    content = captured["messages"][1]["content"]
    preview_item = content[-1]["image_url"]["url"]
    assert preview_item.startswith("data:image/jpeg;base64,")
    preview_bytes = base64.b64decode(preview_item.split(",", 1)[1])
    assert len(preview_bytes) <= llm.MAX_PROVIDER_IMAGE_BYTES


def test_local_only_policy_blocks_before_provider_call(tmp_path, monkeypatch):
    import asyncio
    from app import llm

    source = tmp_path / "source.png"
    Image.new("RGB", (10, 10), "white").save(source)
    called = False

    async def fake_acompletion(**kwargs):
        nonlocal called
        called = True
        raise AssertionError("Provider must not be called in local-only mode.")

    async def progress(_message):
        return None

    monkeypatch.setattr(llm, "acompletion", fake_acompletion)
    from types import SimpleNamespace
    monkeypatch.setattr(llm, "settings", SimpleNamespace(privacy_mode="local_only", provider="openai", model="gpt-4o"))
    with pytest.raises(PermissionError, match="blocks hosted LLM providers"):
        asyncio.run(llm.generate_svg(
            guidance="guidance", original_path=source, original_name="source.png",
            previous_svg=None, instructions="do not send", progress=progress,
        ))
    assert not called
