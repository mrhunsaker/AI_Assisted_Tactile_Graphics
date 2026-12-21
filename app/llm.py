"""Streaming LLM generation through LiteLLM's unified provider interface."""
import base64
import mimetypes
from pathlib import Path
from litellm import acompletion
from app.config import settings

def _provider_model() -> str:
    model = settings.model.strip()
    if settings.provider == "ollama" and not model.startswith("ollama"):
        return f"ollama_chat/{model}"
    if settings.provider == "gemini" and not model.startswith("gemini/"):
        return f"gemini/{model}"
    if settings.provider == "openrouter" and not model.startswith("openrouter/"):
        return f"openrouter/{model}"
    return model

def _image_url(path: Path) -> str | None:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if not mime.startswith("image/"):
        return None
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"

async def generate_svg(*, guidance: str, original_path: Path, original_name: str,
                       iteration_svg: str | None, instructions: str,
                       progress) -> str:
    """Generate a complete replacement SVG and stream progress text to the UI."""
    system = (
        "You are an expert accessible tactile-graphics SVG designer. Follow the supplied "
        "JSON guidance as binding design instructions. Return ONLY a complete standalone SVG "
        "document, beginning with <svg or an XML declaration. Do not return Markdown fences. "
        "Do not claim certification. Preserve meaningful spatial relationships while simplifying "
        "for tactile legibility. Include Inkscape-editable layers and a companion-key-conscious "
        "abbreviation strategy. If requirements conflict, prioritize tactile safety and explain "
        "nothing outside the SVG."
    )
    user_text = (
        f"Original uploaded asset: {original_name}.\n"
        f"USER INSTRUCTIONS:\n{instructions or 'Create a tactile equivalent of the uploaded image.'}\n\n"
        "Create a new SVG from scratch; do not edit or embed the source raster. Use physical "
        "units, the required layer structure, Unicode Braille labels only, and the guidance below.\n\n"
        f"GUIDANCE JSON / SPECIFICATION:\n{guidance}"
    )
    content = [{"type": "text", "text": user_text}]
    image_url = _image_url(original_path)
    if image_url:
        content.append({"type": "image_url", "image_url": {"url": image_url}})
    else:
        content.append({"type": "text", "text": "Original SVG source follows:\n" + original_path.read_text(encoding="utf-8")})
    if iteration_svg:
        content.append({"type": "text", "text": "PREVIOUS GENERATED SVG (refine this while retaining original intent):\n" + iteration_svg})
    messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
    await progress(f"Connecting to {settings.provider} ({_provider_model()})…")
    response = await acompletion(model=_provider_model(), messages=messages, stream=True,
                                 temperature=0.2, max_tokens=16000)
    chunks = []
    async for chunk in response:
        delta = chunk.choices[0].delta
        token = getattr(delta, "content", None)
        if isinstance(token, str) and token:
            chunks.append(token)
            await progress(token)
    result = "".join(chunks).strip()
    result = result.removeprefix("```svg").removeprefix("```xml").removeprefix("```").strip()
    if result.endswith("```"):
        result = result[:-3].rstrip()
    start = result.find("<svg")
    if start < 0:
        start = result.find("<?xml")
    if start > 0:
        result = result[start:]
    if "<svg" not in result:
        raise RuntimeError("The model response did not contain a complete SVG document.")
    return result
