"""NiceGUI tactile graphics generation and human review studio."""
import asyncio
import base64
import html
import json
import mimetypes
from pathlib import Path
import tempfile
from nicegui import ui
from app.config import settings
from app.llm import generate_svg
from app.validator import validate_tactile_svg

ROOT = Path(__file__).resolve().parents[1]
GUIDANCE_PATH = ROOT / "prompts" / "generate-tactile-graphics-standards.json"
SESSION = Path(tempfile.mkdtemp(prefix="tactile-studio-"))
state = {"original": None, "name": None, "svg": None, "iteration": 0}

ui.colors(primary="#8839ef", secondary="#179299", accent="#fe640b",
          dark="#4c4f69", positive="#40a02b", negative="#d20f39", info="#1e66f5", warning="#df8e1d")
ui.add_head_html("""
<style>
body { background:#eff1f5 !important; color:#4c4f69 !important; }
.q-header,.q-drawer { background:#e6e9ef !important; color:#4c4f69 !important; }
.q-card { border:1px solid #ccd0da; border-radius:14px; box-shadow:none; }
.preview { width:100%; height:440px; object-fit:contain; background:#e6e9ef; border:1px dashed #bcc0cc; border-radius:10px; }
.progress-log { height:28vh; min-height:180px; overflow:auto; white-space:pre-wrap; background:#4c4f69; color:#eff1f5; padding:12px; border-radius:10px; font:13px/1.5 monospace; }
</style>
""")

async def log(message: str):
    progress_log.text += ("" if not progress_log.text else "\n") + str(message)
    progress_log.update()
    await asyncio.sleep(0)

def image_data(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")

def render_preview(container, path: Path, label: str):
    container.clear()
    mime = mimetypes.guess_type(path.name)[0] or "image/svg+xml"
    ui.label(label).classes("text-subtitle1").move(container)
    ui.image(image_data(path)).classes("preview").props("fit=contain").move(container)

def render_svg(container, svg: str):
    container.clear()
    ui.label("Generated SVG · iteration " + str(state["iteration"])).classes("text-subtitle1").move(container)
    # A data URL avoids serving untrusted SVG through an arbitrary filesystem path.
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    ui.html(f'<iframe class="preview" sandbox="" src="data:image/svg+xml;base64,{encoded}"></iframe>').classes("w-full").move(container)

async def run_generation(instructions: str):
    if state["original"] is None:
        ui.notify("Upload an image first.", type="warning")
        return
    generate_button.disable()
    iterate_button.disable()
    progress_log.text = ""
    progress_log.update()
    try:
        await log("Reading tactile-graphics guidance…")
        guidance = GUIDANCE_PATH.read_text(encoding="utf-8")
        previous = state["svg"]
        await log("Preparing original asset and iteration context…")
        svg = await generate_svg(guidance=guidance, original_path=state["original"],
                                 original_name=state["name"], iteration_svg=previous,
                                 instructions=instructions, progress=log)
        state["iteration"] += 1
        state["svg"] = svg
        output_path = SESSION / f"tactile-graphic-{state['iteration']}.svg"
        output_path.write_text(svg, encoding="utf-8")
        report = validate_tactile_svg(svg, output_path.name)
        render_svg(output_frame, svg)
        validation_box.clear()
        with validation_box:
            ui.label("Automated structural review").classes("text-subtitle1")
            ui.badge("PASS — no detected errors" if report.valid else "FAIL — errors detected",
                     color="positive" if report.valid else "negative")
            ui.label(f"{report.error_count} errors · {report.warning_count} warnings")
            ui.json_editor({"content": {"json": report.to_dict()}}, on_change=lambda e: None).classes("w-full")
        download_button.enable()
        await log(f"Generation complete. Structural validation: {'PASS' if report.valid else 'FAIL'}.")
        await log("Review the SVG manually. Automated checks do not establish BANA conformance.")
    except Exception as exc:
        await log(f"ERROR: {type(exc).__name__}: {exc}")
        ui.notify(f"Generation failed: {exc}", type="negative")
    finally:
        generate_button.enable()
        iterate_button.enable()

with ui.header().classes("items-center justify-between"):
    ui.label("Tactile Graphics Studio").classes("text-h5 font-bold")
    ui.label(f"{settings.provider.upper()} · {settings.model}").classes("text-caption")

with ui.column().classes("w-full max-w-screen-2xl mx-auto p-4 gap-3"):
    with ui.row().classes("w-full items-center"):
        ui.label("Create, inspect, refine, and export accessible tactile SVGs").classes("text-subtitle1")
        ui.space()
        ui.label("Catppuccin Latte").classes("text-caption")
    with ui.row().classes("w-full items-start gap-4 no-wrap"):
        with ui.card().classes("w-1/2"):
            original_frame = ui.column().classes("w-full")
            ui.label("Original image").classes("text-h6")
            async def handle_upload(event):
                suffix = Path(event.file.name).suffix.lower()
                if suffix not in {".jpg", ".jpeg", ".bmp", ".png", ".svg"}:
                    ui.notify("Supported formats: JPG, BMP, PNG, SVG.", type="negative")
                    return
                data = await event.file.read()
                path = SESSION / ("original" + suffix)
                path.write_bytes(data)
                state.update(original=path, name=event.file.name, svg=None, iteration=0)
                render_preview(original_frame, path, event.file.name)
                output_frame.clear()
                validation_box.clear()
                download_button.disable()
                ui.notify("Original image loaded.")
            ui.upload(on_upload=handle_upload, auto_upload=True,
                      max_file_size=20_000_000).props("accept=.jpg,.jpeg,.bmp,.png,.svg").classes("w-full")
            render_preview(original_frame, ROOT / "docs" / "assets" / "placeholder.svg", "Waiting for upload")
            ui.label("Initial generation instructions").classes("text-subtitle2")
            initial_instructions = ui.textarea(placeholder="Describe intended tactile simplification, audience, page size, or content priorities…").classes("w-full")
            generate_button = ui.button("Generate tactile SVG", on_click=lambda: run_generation(initial_instructions.value)).props("color=primary")
        with ui.card().classes("w-1/2"):
            ui.label("Generated result").classes("text-h6")
            output_frame = ui.column().classes("w-full")
            ui.label("No generated SVG yet.").classes("text-grey")
            ui.label("Refinement instructions").classes("text-subtitle2")
            iteration_instructions = ui.textarea(placeholder="Describe what should change. Each iteration uses the original image and the previous SVG…").classes("w-full")
            iterate_button = ui.button("Refine current SVG", on_click=lambda: run_generation(iteration_instructions.value)).props("color=secondary")
            download_button = ui.button("Download SVG", on_click=lambda: ui.download(state["svg"].encode("utf-8"), "tactile-graphic.svg")).props("color=positive")
            download_button.disable()
            validation_box = ui.column().classes("w-full")
    with ui.card().classes("w-full"):
        ui.label("LLM processing and feedback").classes("text-h6")
        progress_log = ui.label("Waiting for a generation request…").classes("progress-log w-full")
        ui.label("Progress displays streamed model output and application events. Avoid uploading confidential material to hosted providers.").classes("text-caption")

settings.validate()
ui.run(host=settings.host, port=settings.port, title="Tactile Graphics Studio", reload=False)
