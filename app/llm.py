"""Provider-neutral streaming image-to-SVG generation via LiteLLM."""
import base64
import mimetypes
from io import BytesIO
from pathlib import Path

from litellm import acompletion

from app.config import settings

def model_name():
    m=settings.model.strip()
    if settings.provider=="ollama" and not m.startswith("ollama"): return "ollama_chat/"+m
    if settings.provider=="gemini" and not m.startswith("gemini/"): return "gemini/"+m
    if settings.provider=="openrouter" and not m.startswith("openrouter/"): return "openrouter/"+m
    return m

async def generate_svg(*,guidance,original_path:Path,original_name,previous_svg,instructions,progress):
    system=("You design accessible tactile graphics. Follow the supplied guidance. Create a NEW standalone, "
            "Inkscape-editable SVG from the original asset. Return only SVG XML, no Markdown fences. "
            "Use Unicode Braille patterns only for visible labels, preserve spatial relationships, "
            "simplify decorative detail, and never claim standards certification.")
    prompt=(f"Original file: {original_name}\nUser instructions: {instructions or 'Create a tactile equivalent.'}\n"
            "Generate a replacement SVG from scratch, not an edit of the raster.\n"
            f"GUIDANCE:\n{guidance}")
    content=[{"type":"text","text":prompt}]
    mime=mimetypes.guess_type(original_path.name)[0] or ""
    if mime.startswith("image/"):
        data=base64.b64encode(original_path.read_bytes()).decode()
        content.append({"type":"image_url","image_url":{"url":f"data:{mime};base64,{data}"}})
    else:
        content.append({"type":"text","text":"Original SVG source:\n"+original_path.read_text(encoding="utf-8")})
    if previous_svg:
        content.append({"type":"text","text":"PREVIOUS GENERATED SVG TO REFINE:\n"+previous_svg})
    await progress(f"Requesting {settings.provider} / {model_name()}…")
    stream=await acompletion(model=model_name(),messages=[{"role":"system","content":system},{"role":"user","content":content}],
                             stream=True,temperature=0.2,max_tokens=16000)
    parts=[]
    async for chunk in stream:
        value=getattr(chunk.choices[0].delta,"content",None)
        if isinstance(value,str) and value: parts.append(value); await progress(value)
    result="".join(parts).strip()
    result=result.removeprefix("```svg").removeprefix("```xml").removeprefix("```").strip()
    if result.endswith("```"): result=result[:-3].strip()
    start=result.find("<svg")
    if start<0: start=result.find("<?xml")
    if start>0: result=result[start:]
    if "<svg" not in result: raise RuntimeError("Model response did not contain a complete SVG.")
    return result
