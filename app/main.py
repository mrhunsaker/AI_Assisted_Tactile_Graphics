"""Session-isolated NiceGUI tactile graphics studio."""
import asyncio
import base64
import json
import mimetypes
import tempfile
from pathlib import Path

from nicegui import ui

from app.config import settings
from app.llm import generate_svg
from app.preprocess import analyze_figure, run_ocr_fallback
from app.validator import validate_tactile_svg

ROOT = Path(__file__).resolve().parents[1]
GUIDANCE = ROOT / "prompts" / "generate-tactile-graphics-standards.json"
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".bmp", ".png", ".svg"}
MAX_UPLOAD_BYTES = 20_000_000

ui.colors(primary="#8839ef", secondary="#179299", accent="#fe640b", dark="#4c4f69",
          positive="#40a02b", negative="#d20f39", info="#1e66f5", warning="#df8e1d")
ui.add_head_html("""<style>
body{background:#eff1f5!important;color:#4c4f69!important}
.q-header{background:#e6e9ef!important;color:#4c4f69!important}
.q-card{border:1px solid #ccd0da;border-radius:14px;box-shadow:none}
.preview{width:100%;height:420px;object-fit:contain;background:#e6e9ef;border:1px dashed #bcc0cc;border-radius:10px}
.progress{height:29vh;min-height:180px;max-height:420px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#4c4f69;color:#eff1f5;padding:12px;border-radius:10px;font:13px/1.5 monospace}
</style>""")


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


@ui.page("/")
def studio() -> None:
    """Build a fresh workspace and component tree for each browser client."""
    work_dir = Path(tempfile.mkdtemp(prefix="tactile-studio-"))
    state = {
        "original": None, "name": None, "svg": None, "iteration": 0, "busy": False,
        "analysis_report": {}, "analysis_preview": None, "analysis_normalized": None, "preprocessing": False,
    }

    async def log(message: str) -> None:
        updated = (progress.text or "") + ("" if not progress.text else "\n") + str(message)
        progress.text = updated[-60000:]
        progress.update()
        await asyncio.sleep(0)

    def show_original(path: Path) -> None:
        original_frame.clear()
        with original_frame:
            ui.label(state["name"]).classes("text-subtitle1")
            ui.image(data_uri(path)).props(
                'alt="Original uploaded source image; visual inspection is required."'
            ).classes("preview")

    def show_analysis() -> None:
        analysis_frame.clear()
        report = state["analysis_report"]
        with analysis_frame:
            ui.label("Local figure analysis").classes("text-subtitle1").props(
                'role="heading" aria-level="3"'
            )
            if state["analysis_preview"] is not None:
                ui.image(data_uri(state["analysis_preview"])).props(
                    'alt="Locally generated edge-analysis preview; inspect the original image for meaning."'
                ).classes("preview").style("height:240px")
            cv_report = report.get("computer_vision", {})
            cv_status = cv_report.get("status", "not run")
            ocr_status = report.get("ocr", {}).get("status", "not run")
            labels = report.get("ocr", {}).get("labels", [])
            ui.label(
                f"Computer vision: {cv_status} · "
                f"Line segments: {len(cv_report.get('line_segments', []))} · "
                f"Contours: {len(cv_report.get('contours', []))} · "
                f"OCR: {ocr_status} · Candidate labels: {len(labels)}"
            ).props('role="status" aria-live="polite"')
            if ocr_button is not None:\n                if report.get("source_type") == "raster" and ocr_status == "deferred_by_policy":\n                    ocr_button.enable()\n                else:\n                    ocr_button.disable()\n            with ui.expansion("Review detailed analysis findings", value=False).classes("w-full"):
                ui.code(json.dumps(report, ensure_ascii=False, indent=2), language="json").classes("w-full")

    def show_svg(svg: str) -> None:
        output_frame.clear()
        encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        with output_frame:
            ui.label(f"Generated SVG · iteration {state['iteration']}").classes("text-subtitle1")
            ui.html(
                f'<iframe class="preview" title="Generated tactile SVG" sandbox="" '
                f'src="data:image/svg+xml;base64,{encoded}"></iframe>'
            ).classes("w-full")

    async def attempt_ocr_fallback() -> None:
        if state["busy"] or state["preprocessing"]:
            ui.notify("Wait for the current processing step to finish.", type="warning")
            return
        if not state["analysis_normalized"] or not state["analysis_preview"]:
            ui.notify("A raster analysis preview is required before OCR fallback.", type="warning")
            return
        state["busy"] = True
        ocr_button.disable()
        generate_button.disable()
        refine_button.disable()
        await log("STAGE: Explicit last-resort OCR requested; invoking Tesseract…")
        try:
            result = await asyncio.to_thread(
                run_ocr_fallback, state["analysis_normalized"], state["analysis_preview"]
            )
            state["analysis_report"]["ocr"] = result
            report_path = work_dir / "analysis" / "figure-analysis.json"
            report_path.write_text(json.dumps(state["analysis_report"], ensure_ascii=False, indent=2), encoding="utf-8")
            show_analysis()
            await log(f"STAGE: Last-resort OCR {result['status']}; {len(result.get('labels', []))} candidate labels.")
        finally:
            state["busy"] = False
            if state["original"] is not None:
                generate_button.enable()
            if state["svg"] is not None:
                refine_button.enable()

    async def generate(instructions: str, refinement: bool = False) -> None:
        if state["busy"] or state["preprocessing"]:
            ui.notify("Wait for the current processing step to finish.", type="warning")
            return
        if state["original"] is None:
            ui.notify("Upload an image first.", type="warning")
            return
        if refinement and state["svg"] is None:
            ui.notify("Generate an SVG before requesting a refinement.", type="warning")
            return
        state["busy"] = True
        generate_button.disable()
        refine_button.disable()
        progress.text = ""
        progress.update()
        try:
            await log("Loading extracted JSON standards guidance…")
            guidance = GUIDANCE.read_text(encoding="utf-8")
            await log("STAGE: Preparing original source and local figure-analysis context…")
            svg = await generate_svg(
                guidance=guidance,
                original_path=state["original"],
                original_name=state["name"],
                previous_svg=state["svg"] if refinement else None,
                instructions=instructions,
                progress=log,
                analysis_report=state["analysis_report"],
                analysis_preview_path=state["analysis_preview"],
                on_prompt=lambda value: set_prompt_preview(value),
            )
            await log("STAGE: Running structural SVG validation…")
            report = validate_tactile_svg(
                svg,
                svg_name=f"iteration-{state['iteration'] + 1}.svg",
                standards=json.loads(guidance),
            )
            state["iteration"] += 1
            state["svg"] = svg
            (work_dir / f"iteration-{state['iteration']}.svg").write_text(svg, encoding="utf-8")
            show_svg(svg)
            validation.clear()
            with validation:
                ui.label("Structural validation").classes("text-subtitle1").props(
                'role="heading" aria-level="3"'
            )
                ui.badge(
                    "No detected errors" if report.valid else "Errors detected",
                    color="positive" if report.valid else "negative",
                )
                ui.label(f"{report.error_count} errors · {report.warning_count} warnings")
                ui.code(json.dumps(report.to_dict(), indent=2), language="json").classes("w-full")
            download_button.enable()
            refine_button.enable()
            await log("STAGE: SVG validation complete.")
            await log("COMPLETE: Generation finished. Structural checks are not BANA certification.")
        except Exception as exc:
            await log(f"ERROR: {type(exc).__name__}: {exc}")
            ui.notify(f"Generation failed: {exc}", type="negative")
        finally:
            state["busy"] = False
            if state["original"] is not None and not state["preprocessing"]:
                generate_button.enable()
            else:
                generate_button.disable()
            if state["svg"] is not None:
                refine_button.enable()
            else:
                refine_button.disable()

    async def on_upload(event) -> None:
        if state["busy"] or state["preprocessing"]:
            ui.notify("Wait for the current processing step to finish before replacing the source.", type="warning")
            return
        suffix = Path(event.file.name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            ui.notify("Supported formats: JPG, BMP, PNG, and SVG.", type="negative")
            return
        raw = await event.file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            ui.notify("The upload exceeds the 20 MB limit.", type="negative")
            return
        if suffix == ".svg":
            try:
                from defusedxml import ElementTree
                from defusedxml.common import DefusedXmlException
                ElementTree.fromstring(raw)
            except (ElementTree.ParseError, DefusedXmlException) as exc:
                ui.notify(f"Invalid or unsafe SVG upload: {exc}", type="negative")
                return
        path = work_dir / ("original" + suffix)
        path.write_bytes(raw)
        progress.text = ""
        progress.update()
        state.update(
            original=path, name=event.file.name, svg=None, iteration=0,
            analysis_report={}, analysis_preview=None, analysis_normalized=None, preprocessing=True,
        )
        show_original(path)
        output_frame.clear()
        validation.clear()
        download_button.disable()
        generate_button.disable()
        refine_button.disable()
        await log(f"STAGE: Source loaded ({len(raw):,} bytes); original retained unchanged.")
        await log("STAGE: Running local figure preprocessing…")
        try:
            result = await asyncio.to_thread(analyze_figure, path, work_dir / "analysis")
            state["analysis_report"] = result["report"]
            state["analysis_preview"] = result["preview_path"]
            show_analysis()
            await log(
                "STAGE: Local analysis "
                + ("completed." if result["status"] == "complete" else "skipped for vector SVG input.")
            )
        except Exception as exc:
            state["analysis_report"] = {
                "status": "unavailable",
                "message": f"Local preprocessing could not complete: {type(exc).__name__}: {exc}",
                "limitations": ["Generation can continue using the unchanged original source."],
            }
            state["analysis_preview"] = None
            show_analysis()
            await log(f"WARNING: Local preprocessing unavailable ({type(exc).__name__}); original remains usable.")
        finally:
            state["preprocessing"] = False
            generate_button.enable()

    prompt_preview = None

    def set_prompt_preview(value: str) -> None:
        if prompt_preview is not None:
            prompt_preview.value = value
            prompt_preview.update()

    settings.validate()
    with ui.header().classes("items-center justify-between"):
        ui.label("Tactile Graphics Studio").classes("text-h5 font-bold").props(
            'role="heading" aria-level="1"'
        )
        ui.label(f"{settings.provider.upper()} · {settings.model} · Catppuccin Latte").classes("text-caption")
    with ui.column().classes("w-full max-w-screen-2xl mx-auto p-4 gap-3"):
        ui.label("Create, inspect, refine, and export tactile graphics").classes("text-subtitle1")
        with ui.row().classes("w-full items-start gap-4"):
            with ui.card().classes("w-full md:w-1/2"):
                ui.label("Original image").classes("text-h6").props('role="heading" aria-level="2"')
                original_frame = ui.column().props(
                    'role="region" aria-label="Original source image preview"'
                ).classes("w-full")
                uploader = ui.upload(
                    on_upload=on_upload, auto_upload=True, max_file_size=MAX_UPLOAD_BYTES
                ).props(
                    'accept=".jpg,.jpeg,.bmp,.png,.svg" aria-label="Upload original image file"'
                ).classes("w-full")
                ui.add_body_html(f"""
                    <script>
                    (() => {{
                      const rootId = "{uploader.id}";
                      const applyNames = () => {{
                        const root = document.getElementById(rootId);
                        if (!root) return false;
                        const input = root.querySelector('input[type="file"]');
                        if (input) {{
                          input.setAttribute("aria-label", "Choose original image file");
                          input.setAttribute("title", "Choose original image file");
                        }}
                        root.querySelectorAll(".q-uploader__header .q-btn").forEach((button) => {{
                          button.setAttribute("aria-label", "Choose original image file");
                          button.setAttribute("title", "Choose original image file");
                        }});
                        return Boolean(input);
                      }};
                      if (!applyNames()) {{
                        const observer = new MutationObserver(() => {{
                          if (applyNames()) observer.disconnect();
                        }});
                        observer.observe(document.body, {{childList: true, subtree: true}});
                      }}
                    }})();
                    </script>
                """)
                analysis_frame = ui.column().props(
                    'role="region" aria-label="Local figure analysis findings"'
                ).classes("w-full")
                ocr_button = ui.button("Try OCR fallback (last resort)", on_click=attempt_ocr_fallback).props("color=warning outline")\n                ocr_button.disable()\n                ui.label("Tesseract is not run during upload or normal generation. Use this action only when visual and geometric analysis is insufficient.").classes("text-caption")\n                initial = ui.textarea(
                    label="Initial instructions",
                    placeholder="Describe tactile simplification, audience, page size, or content priorities…",
                ).classes("w-full")
                generate_button = ui.button(
                    "Generate new SVG", on_click=lambda: generate(initial.value)
                ).props("color=primary")
                generate_button.disable()
            with ui.card().classes("w-1/2"):
                ui.label("Generated result").classes("text-h6").props('role="heading" aria-level="2"')
                output_frame = ui.column().props(
                    'role="region" aria-label="Generated SVG preview"'
                ).classes("w-full")
                ui.label("No generated result yet.").classes("text-grey")
                feedback = ui.textarea(
                    label="Refinement instructions",
                    placeholder="Describe the changes needed…",
                ).classes("w-full")
                refine_button = ui.button(
                    "Refine current SVG", on_click=lambda: generate(feedback.value, True)
                ).props("color=secondary")
                refine_button.disable()
                download_button = ui.button(
                    "Download SVG",
                    on_click=lambda: ui.download(state["svg"].encode("utf-8"), "tactile-graphic.svg"),
                ).props("color=positive")
                download_button.disable()
                validation = ui.column().props(
                    'role="region" aria-label="SVG structural validation report"'
                ).classes("w-full")
        with ui.card().classes("w-full"):
            ui.label("LLM processing and feedback").classes("text-h6").props(
                'role="heading" aria-level="2"'
            )
            progress = ui.label("Waiting for a generation request…").classes("progress w-full").props(
                'role="log" aria-live="polite" aria-relevant="additions text" '
                'aria-atomic="false" aria-label="Generation progress and streamed model response" tabindex="0"'
            )
            with ui.expansion("Inspect the exact prompt sent to the provider", value=False).classes("w-full"):
                prompt_preview = ui.textarea(
                    label="Assembled prompt",
                    value="",
                    placeholder="The prompt will appear here before the provider request.",
                ).props('readonly aria-label="Exact assembled prompt sent to the model"').classes("w-full")
            ui.label(
                "Hosted providers receive the original source image and local analysis preview. "
                "The app shows the request and response stream, not hidden model reasoning."
            ).classes("text-caption")


settings.validate()
ui.run(host=settings.host, port=settings.port, title="Tactile Graphics Studio", reload=False)
