"""Provider-neutral streaming image-to-SVG generation via LiteLLM."""
import base64
import mimetypes
from io import BytesIO
from pathlib import Path

from litellm import acompletion
from PIL import Image

from app.config import settings


def model_name() -> str:
    model = settings.model.strip()
    prefixes = {
        "ollama": "ollama_chat/",
        "gemini": "gemini/",
        "openrouter": "openrouter/",
    }
    prefix = prefixes.get(settings.provider)
    if prefix and not model.startswith(prefix):
        return prefix + model
    return model


async def generate_svg(
    *,
    guidance: str,
    original_path: Path,
    original_name: str,
    previous_svg: str | None,
    instructions: str,
    progress,
) -> str:
    system = (
        "You design accessible tactile graphics. Follow the supplied guidance. "
        "Create a NEW standalone, Inkscape-editable SVG from the original asset. "
        "Return only SVG XML, without Markdown fences. Use Unicode Braille patterns "
        "only for visible labels, preserve spatial relationships, simplify decorative "
        "detail, and never claim standards certification."
    )
    prompt = (
        f"Original file: {original_name}\n"
        f"User instructions: {instructions.strip() or 'Create a tactile equivalent.'}\n"
        "Generate a replacement SVG from scratch, not an edit of the raster. "
        "Preserve the original source as the immutable reference.\n"
        f"GUIDANCE:\n{guidance}"
    )
    content = [{"type": "text", "text": prompt}]
    mime = mimetypes.guess_type(original_path.name)[0] or ""

    if mime.startswith("image/") and mime != "image/svg+xml":
        image_bytes = original_path.read_bytes()
        if original_path.suffix.lower() == ".bmp":
            with Image.open(original_path) as image:
                converted = BytesIO()
                image.convert("RGB").save(converted, format="PNG")
                image_bytes = converted.getvalue()
            mime = "image/png"
        encoded = base64.b64encode(image_bytes).decode("ascii")
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}})
    else:
        content.append(
            {
                "type": "text",
                "text": "Original SVG source (immutable reference):\n"
                + original_path.read_text(encoding="utf-8"),
            }
        )

    if previous_svg:
        content.append(
            {
                "type": "text",
                "text": "PREVIOUS GENERATED SVG TO REFINE. Apply the new feedback while retaining the original source context:\n"
                + previous_svg,
            }
        )

    await progress(f"Connecting to {settings.provider} / {model_name()}…")
    stream = await acompletion(
        model=model_name(),
        messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
        stream=True,
        temperature=0.2,
        max_tokens=16000,
    )
    parts: list[str] = []
    async for chunk in stream:
        delta = getattr(chunk.choices[0], "delta", None)
        value = getattr(delta, "content", None)
        if isinstance(value, str) and value:
            parts.append(value)
            await progress(value)
        elif isinstance(value, list):
            for item in value:
                text = item.get("text") if isinstance(item, dict) else None
                if text:
                    parts.append(text)
                    await progress(text)

    result = "".join(parts).strip()
    for fence in (chr(96) * 3 + "svg", chr(96) * 3 + "xml", chr(96) * 3):
        if result.startswith(fence):
            result = result[len(fence):].strip()
            break
    if result.endswith(chr(96) * 3):
        result = result[:-3].strip()
    start = result.find("<svg")
    if start < 0:
        start = result.find("<?xml")
    if start > 0:
        result = result[start:]
    if "<svg" not in result:
        raise RuntimeError("The model response did not contain SVG markup.")
    return result
