"""Session-isolated NiceGUI tactile graphics studio."""
import asyncio
import base64
import io
import json
import mimetypes
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from nicegui import ui
from PIL import Image

from app.batch_workflow import (
    MAX_BATCH_DOCUMENTS,
    MAX_BATCH_PAGES,
    MAX_BATCH_SOURCE_BYTES,
    MAX_BATCH_TOTAL_PIXELS,
    expand_batch_documents,
    update_page_result,
)
from app.companion import build_companion_worksheet
from app.companion_document import (
    build_accessible_companion_document,
    validate_companion_content,
)
from app.config import settings
from app.geometry_editor import (
    edit_svg_element,
    ensure_editable_ids,
    inspect_editable_elements,
)
from app.label_editor import (
    add_label,
    export_reviewed_labels,
    remove_label,
    update_label,
    validate_label,
)
from app.lifecycle import can_download_svg, operation_status_message
from app.llm import generate_svg
from app.mask_editor import (
    copy_masks,
    merge_masks,
    paint_mask,
    render_mask_preview,
    split_mask,
)
from app.output_profiles import apply_output_calibration, build_output_config
from app.preprocess import analyze_figure
from app.project_store import MAX_ARCHIVE_BYTES as MAX_PROJECT_ARCHIVE_BYTES
from app.project_store import (
    ProjectArchiveError,
    build_project_archive,
    load_project_archive,
    new_revision,
)
from app.semantic import analyze_semantics
from app.slimsam import generate_slimsam_svg, render_slimsam_masks
from app.svg_safety import validate_svg_safety
from app.ueb import translate_reviewed_labels
from app.uploads import ALLOWED_SUFFIXES, MAX_UPLOAD_BYTES, validate_upload
from app.validator import validate_tactile_svg

ROOT = Path(__file__).resolve().parents[1]
GUIDANCE = ROOT / "prompts" / "generate-tactile-graphics-standards.json"


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


@ui.page("/")
def studio() -> None:
    """Build a fresh workspace and component tree for each browser client."""
    # Catppuccin Latte palette. Keep Quasar component tokens and custom surfaces in sync.
    ui.colors(primary="#1e66f5", secondary="#179299", accent="#8839ef", dark="#4c4f69",
              positive="#40a02b", negative="#d20f39", info="#1e66f5", warning="#df8e1d")
    ui.add_head_html("""<style>
    :root{
      color-scheme:light;
      --ctp-rosewater:#dc8a78;--ctp-flamingo:#dd7878;--ctp-pink:#ea76cb;
      --ctp-mauve:#8839ef;--ctp-red:#d20f39;--ctp-maroon:#e64553;
      --ctp-peach:#fe640b;--ctp-yellow:#df8e1d;--ctp-green:#40a02b;
      --ctp-teal:#179299;--ctp-sky:#04a5e5;--ctp-sapphire:#209fb5;
      --ctp-blue:#1e66f5;--ctp-lavender:#7287fd;--ctp-text:#4c4f69;
      --ctp-subtext1:#5c5f77;--ctp-subtext0:#6c6f85;--ctp-overlay0:#9ca0b0;
      --ctp-surface0:#ccd0da;--ctp-surface1:#bcc0cc;--ctp-surface2:#acb0be;
      --ctp-base:#eff1f5;--ctp-mantle:#e6e9ef;--ctp-crust:#dce0e8;
    }
    body{background:var(--ctp-base)!important;color:var(--ctp-text)!important}
    .q-header{background:var(--ctp-mantle)!important;color:var(--ctp-text)!important;border-bottom:1px solid var(--ctp-surface0)}
    .q-card{background:var(--ctp-mantle)!important;color:var(--ctp-text)!important;border:1px solid var(--ctp-surface0);border-radius:14px;box-shadow:none}
    .q-field__control,.q-field__native,.q-field__label,.q-checkbox__label,.q-radio__label,.q-toggle__label{color:var(--ctp-text)}
    .q-field--outlined .q-field__control:before{border-color:var(--ctp-overlay0)}
    .q-field--focused .q-field__control:after{border-color:var(--ctp-blue)}
    .q-separator{background:var(--ctp-surface0)}
    .q-btn{font-weight:600}
    .q-btn.bg-primary{background:var(--ctp-blue)!important;color:#ffffff!important}
    .q-btn.bg-secondary{background:var(--ctp-mantle)!important;color:var(--ctp-text)!important;border:1px solid var(--ctp-teal)!important}
    .q-btn.bg-positive{background:var(--ctp-mantle)!important;color:var(--ctp-text)!important;border:1px solid var(--ctp-green)!important}
    .q-badge.bg-positive{background:var(--ctp-mantle)!important;color:var(--ctp-text)!important;border:1px solid var(--ctp-green)!important}
    .q-badge.bg-negative{background:var(--ctp-red)!important;color:#ffffff!important}
    .q-uploader__header{display:none!important}
    .q-uploader__header .q-btn,.q-uploader__header .q-uploader__subtitle{color:var(--ctp-base)!important}
    .preview{width:100%;height:420px;object-fit:contain;background:var(--ctp-crust);border:1px dashed var(--ctp-overlay0);border-radius:10px}
    .progress{height:29vh;min-height:180px;max-height:420px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:var(--ctp-mantle);color:var(--ctp-text);border:1px solid var(--ctp-surface0);padding:12px;border-radius:10px;font:13px/1.5 monospace}
    .skip-link{position:absolute;z-index:10000;top:-100px;left:12px;padding:12px 16px;background:var(--ctp-text);color:var(--ctp-base);border:3px solid var(--ctp-mauve);border-radius:8px}
    a.nicegui-link.skip-link{color:var(--ctp-base)!important;background:var(--ctp-text)!important}
    .skip-link:focus{top:12px}
    :focus-visible{outline:3px solid var(--ctp-blue)!important;outline-offset:3px!important}
    button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid var(--ctp-blue)!important;outline-offset:3px!important}
    @media(max-width:900px){.preview{height:min(42vh,340px)}}
    @media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
    </style>""")

    work_dir = Path(tempfile.mkdtemp(prefix="tactile-studio-"))
    state = {
        "original": None, "name": None, "svg": None, "svg_valid": False, "iteration": 0, "busy": False,
        "analysis_report": {}, "analysis_preview": None, "analysis_image": None, "preprocessing": False,
        "reviewed_labels": [], "manual_prompts": [], "semantic_busy": False, "companion": None, "cleanup_pending": False,
        "mask_labels": [], "mask_masks": [], "mask_initial": [], "mask_initial_labels": [], "mask_history": [],
        "geometry_initial_svg": None, "geometry_history": [], "geometry_selected_id": None,
        "ueb_grade": 1, "ueb_preview_labels": {},
        "companion_document": None, "companion_document_issues": [],
        "companion_parity_issues": [],
        "companion_metadata": {
            "title": "", "overview": "", "long_description": "",
            "reading_order": "", "key_entries": "", "tactile_conventions": "",
        },
        "project_revisions": [], "project_shared_assets": {},
        "generation_provenance": None,
        "batch_pages": [], "batch_errors": [], "active_batch_index": None,
        "batch_document_count": 0, "batch_source_bytes": 0, "batch_total_pixels": 0,
    }

    def cleanup_workspace() -> None:
        """Remove per-client files only after processing has stopped."""
        state["cleanup_pending"] = True
        if not state["busy"] and not state["preprocessing"]:
            shutil.rmtree(work_dir, ignore_errors=True)

    ui.context.client.on_disconnect(cleanup_workspace)

    project_revision_select = None
    restore_revision_button = None
    batch_page_select = None
    batch_page_status = None
    batch_upload_lock = asyncio.Lock()

    class ClientDisconnected(Exception):
        """Stop an operation when its browser client disconnects."""

    def _mask_assets(prefix: str, masks: list) -> tuple[list[str | None], dict[str, bytes]]:
        """Encode editable masks as bounded grayscale PNG assets."""
        if len(masks) > 200:
            raise ValueError("Projects support at most 200 editable masks per state.")
        refs: list[str | None] = []
        assets: dict[str, bytes] = {}
        for index, mask in enumerate(masks):
            if mask is None:
                refs.append(None)
                continue
            import numpy as np

            binary = np.asarray(mask, dtype=bool)
            if binary.ndim != 2 or binary.size > 50_000_000:
                raise ValueError("Project masks must be two-dimensional and no larger than 50 megapixels.")
            name = f"{prefix}_{index:03d}.png"
            buffer = io.BytesIO()
            Image.fromarray(binary.astype("uint8") * 255).save(buffer, format="PNG")
            assets[name] = buffer.getvalue()
            refs.append(name)
        return refs, assets

    def _capture_project_snapshot() -> tuple[dict, dict[str, bytes]]:
        """Capture all durable session data without serializing live UI objects or paths."""
        if state["original"] is None or state["name"] is None:
            raise ValueError("Upload a source figure before saving a project.")
        source_name = Path(state["name"]).name
        if (
            source_name != state["name"] or "\\" in source_name or len(source_name) > 255
            or any(ord(char) < 32 or ord(char) == 127 for char in source_name)
        ):
            raise ValueError("The source filename is not safe to store in a project.")
        if (
            len(state["reviewed_labels"]) > 200 or len(state["manual_prompts"]) > 500
            or len(state["mask_labels"]) > 200 or len(state["mask_initial_labels"]) > 200
        ):
            raise ValueError("Project state exceeds the supported label, prompt, or mask count.")
        assets: dict[str, bytes] = {}
        source_asset = "source" + Path(source_name).suffix.lower()
        assets[source_asset] = Path(state["original"]).read_bytes()
        analysis_asset = None
        if state.get("analysis_image") is not None:
            analysis_asset = "analysis.png"
            assets[analysis_asset] = Path(state["analysis_image"]).read_bytes()
        preview_asset = None
        if state.get("analysis_preview") is not None:
            preview_asset = "preview.png"
            assets[preview_asset] = Path(state["analysis_preview"]).read_bytes()

        mask_refs, mask_assets = _mask_assets("mask_current", state["mask_masks"])
        assets.update(mask_assets)
        initial_refs, initial_assets = _mask_assets("mask_initial", state["mask_initial"])
        assets.update(initial_assets)
        svg_asset = None
        if state["svg"] is not None:
            svg_asset = "svg_current.svg"
            assets[svg_asset] = state["svg"].encode("utf-8")
        geometry_initial_asset = None
        if state["geometry_initial_svg"] is not None:
            geometry_initial_asset = "svg_geometry_baseline.svg"
            assets[geometry_initial_asset] = state["geometry_initial_svg"].encode("utf-8")
        geometry_history_assets = []
        for index, previous_svg in enumerate(state["geometry_history"][-30:]):
            name = f"svg_geometry_history_{index:02d}.svg"
            assets[name] = previous_svg.encode("utf-8")
            geometry_history_assets.append(name)
        companion_asset = None
        if state["companion"] is not None:
            companion_asset = "companion_ueb.md"
            assets[companion_asset] = state["companion"].encode("utf-8")
        companion_document_asset = None
        if state["companion_document"] is not None:
            companion_document_asset = "companion_accessible.html"
            assets[companion_document_asset] = state["companion_document"].encode("utf-8")

        output_config = current_output_config()
        batch_page_entries = []
        batch_asset_bytes = 0
        for index, page in enumerate(state["batch_pages"]):
            source_ref = f"batch_source_{index:03d}.png"
            source_bytes = Path(page["source_path"]).read_bytes()
            if len(source_bytes) > 50_000_000:
                raise ValueError("A batch page source exceeds the 50 MB project asset limit.")
            batch_asset_bytes += len(source_bytes)
            if batch_asset_bytes > 150_000_000:
                raise ValueError("Batch page assets exceed the 150 MB project persistence limit.")
            assets[source_ref] = source_bytes
            result = page.get("result", {})
            svg_ref = None
            if result.get("svg") is not None:
                svg_ref = f"batch_svg_{index:03d}.svg"
                svg_bytes = result["svg"].encode("utf-8")
                if len(svg_bytes) > 50_000_000:
                    raise ValueError("A batch page SVG exceeds the 50 MB project asset limit.")
                batch_asset_bytes += len(svg_bytes)
                if batch_asset_bytes > 150_000_000:
                    raise ValueError("Batch page assets exceed the 150 MB project persistence limit.")
                assets[svg_ref] = svg_bytes
            batch_page_entries.append({
                "source_name": page["source_name"], "page_index": page["page_index"],
                "page_name": page["page_name"], "width": page["width"], "height": page["height"],
                "source_asset": source_ref, "settings": page.get("settings", {}),
                "svg_asset": svg_ref, "svg_valid": bool(result.get("svg_valid", False)),
                "parity_clear": bool(result.get("parity_clear", False)),
                "iteration": int(result.get("iteration", 0)), "provenance": result.get("provenance"),
            })
        snapshot = {
            "source_name": source_name,
            "source_asset": source_asset,
            "analysis_image_asset": analysis_asset,
            "analysis_preview_asset": preview_asset,
            "iteration": int(state["iteration"]),
            "svg_asset": svg_asset,
            "geometry_initial_asset": geometry_initial_asset,
            "geometry_history_assets": geometry_history_assets,
            "companion_asset": companion_asset,
            "companion_document_asset": companion_document_asset,
            "analysis_report": state["analysis_report"],
            "reviewed_labels": state["reviewed_labels"],
            "manual_prompts": state["manual_prompts"],
            "mask_labels": state["mask_labels"],
            "mask_refs": mask_refs,
            "mask_initial_refs": initial_refs,
            "mask_initial_labels": state["mask_initial_labels"],
            "mask_history": [],
            "geometry_selected_id": state["geometry_selected_id"],
            "ueb_grade": state["ueb_grade"],
            "companion_metadata": state["companion_metadata"],
            "output_config": output_config,
            "initial_instructions": initial.value or "",
            "refinement_instructions": feedback.value or "",
            "prompt_preview": prompt_preview.value or "",
            "generation_provenance": state["generation_provenance"],
            "batch_pages": batch_page_entries,
            "batch_errors": [str(error)[:1000] for error in state["batch_errors"][:100]],
            "batch_document_count": state["batch_document_count"],
            "batch_source_bytes": state["batch_source_bytes"],
        }
        project = {
            "state": snapshot,
            "provenance": {
                "application": "AI-Assisted Tactile Graphics Studio",
                "schema_version": 1,
                "saved_at": datetime.now(UTC).isoformat(),
                "saved_with_provider": settings.provider,
                "saved_with_model": settings.model,
                "generation": state["generation_provenance"],
                "generation_iteration": int(state["iteration"]),
            },
        }
        return project, assets

    def _decode_mask_refs(refs: Any, assets: dict[str, bytes], expected_size: tuple[int, int] | None) -> list:
        if not isinstance(refs, list) or len(refs) > 200:
            raise ValueError("Project mask references are invalid or exceed 200 slots.")
        try:
            import numpy as np
        except ImportError as exc:
            if any(name is not None for name in refs):
                raise ValueError("This project contains editable masks. Install the vision or SlimSAM dependencies to restore them.") from exc
            return [None for _ in refs]
        masks = []
        for name in refs:
            if name is None:
                masks.append(None)
                continue
            if not isinstance(name, str) or name not in assets:
                raise ValueError("A project mask asset is missing.")
            try:
                with Image.open(io.BytesIO(assets[name])) as image:
                    if image.format != "PNG" or image.width < 1 or image.height < 1 or image.width * image.height > 50_000_000:
                        raise ValueError("A project mask must be PNG and no larger than 50 megapixels.")
                    image.load()
                    if image.mode not in {"1", "L"}:
                        image = image.convert("L")
                    if expected_size is not None and image.size != expected_size:
                        raise ValueError("A project mask does not match the normalized source dimensions.")
                    masks.append(np.asarray(image, dtype="uint8").copy() > 0)
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                raise ValueError(f"Could not decode project mask {name!r}: {exc}") from exc
        return masks

    def _restore_project(project: dict, assets: dict[str, bytes]) -> None:
        """Validate and restore a project snapshot; never trust archived paths or SVG validity."""
        from app.output_profiles import build_output_config

        snapshot = project.get("state")
        if not isinstance(snapshot, dict):
            raise TypeError("Project state must be an object.")
        source_name = snapshot.get("source_name")
        source_asset = snapshot.get("source_asset")
        if (
            not isinstance(source_name, str) or Path(source_name).name != source_name
            or "\\" in source_name or len(source_name) > 255
            or any(ord(char) < 32 or ord(char) == 127 for char in source_name)
            or Path(source_name).suffix.lower() not in ALLOWED_SUFFIXES
            or not isinstance(source_asset, str) or source_asset not in assets
        ):
            raise ValueError("Project source filename or asset reference is invalid.")
        raw = assets[source_asset]
        if len(raw) > MAX_UPLOAD_BYTES:
            raise ValueError("Project source exceeds the 20 MB upload limit.")
        upload_error = validate_upload(raw, Path(source_name).suffix.lower())
        if upload_error:
            raise ValueError(f"Project source failed validation: {upload_error}")
        if Path(source_name).suffix.lower() == ".svg":
            validate_svg_safety(raw.decode("utf-8-sig"))

        output = snapshot.get("output_config")
        if not isinstance(output, dict):
            raise TypeError("Project output settings must be an object.")
        output_config = build_output_config(
            paper_size=output.get("paper_size", "letter"),
            device_profile=output.get("device_profile", "swell"),
            index_braille_size_mm=output.get("index_braille_size_mm") or 2.5,
            viewplus_braille_standard=output.get("viewplus_braille_standard") or "American Library of Congress",
            margin_x_mm=output.get("page_margin_x_mm"),
            margin_y_mm=output.get("page_margin_y_mm"),
            calibration_scale_x_pct=output.get("calibration_scale_x_pct", 100),
            calibration_scale_y_pct=output.get("calibration_scale_y_pct", 100),
            calibration_offset_x_mm=output.get("calibration_offset_x_mm", 0),
            calibration_offset_y_mm=output.get("calibration_offset_y_mm", 0),
            minimum_feature_spacing_mm=output.get("minimum_feature_spacing_mm"),
            braille_dot_pitch_mm=output.get("braille_dot_pitch_mm", 2.5),
            braille_dot_radius_mm=output.get("braille_dot_radius_mm", 0.72),
            braille_cell_pitch_mm=output.get("braille_cell_pitch_mm", 6.2),
        )

        analysis_name = snapshot.get("analysis_image_asset")
        preview_name = snapshot.get("analysis_preview_asset")
        analysis_path = None
        preview_path = None
        if Path(source_name).suffix.lower() == ".svg" and (analysis_name is not None or preview_name is not None):
            raise ValueError("SVG-source projects must not contain raster analysis assets.")
        if analysis_name is not None:
            if not isinstance(analysis_name, str) or analysis_name not in assets:
                raise ValueError("Project normalized analysis image is missing.")
            try:
                with Image.open(io.BytesIO(assets[analysis_name])) as image:
                    if image.format != "PNG":
                        raise ValueError("Project normalized analysis image must be PNG.")
                    image.verify()
                with Image.open(io.BytesIO(assets[analysis_name])) as image:
                    if image.width < 1 or image.height < 1 or image.width * image.height > 50_000_000:
                        raise ValueError("Project analysis image exceeds the 50-megapixel limit.")
                    image.load()
            except (OSError, Image.DecompressionBombError) as exc:
                raise ValueError(f"Project analysis image is invalid: {exc}") from exc
            analysis_path = work_dir / "project-analysis.png"
            analysis_path.write_bytes(assets[analysis_name])
        if preview_name is not None:
            if analysis_path is None:
                raise ValueError("A project analysis preview requires its normalized source image.")
            if not isinstance(preview_name, str) or preview_name not in assets:
                raise ValueError("Project analysis preview is missing.")
            try:
                with Image.open(io.BytesIO(assets[preview_name])) as image:
                    if image.format != "PNG" or image.width * image.height > 50_000_000:
                        raise ValueError("Project analysis preview must be a PNG within the 50-megapixel limit.")
                    image.verify()
            except (OSError, Image.DecompressionBombError) as exc:
                raise ValueError(f"Project analysis preview is invalid: {exc}") from exc
            preview_path = work_dir / "project-preview.png"
            preview_path.write_bytes(assets[preview_name])

        report = snapshot.get("analysis_report", {})
        if not isinstance(report, dict):
            raise TypeError("Project analysis report must be an object.")
        for key in ("computer_vision", "ocr", "semantic"):
            if key in report and not isinstance(report[key], dict):
                raise ValueError(f"Project analysis report section {key!r} is invalid.")
        cv_report = report.get("computer_vision", {})
        if any(not isinstance(cv_report.get(key, []), list) for key in ("line_segments", "contours")):
            raise ValueError("Project computer-vision findings are invalid.")
        semantic_report = report.get("semantic", {})
        if "regions" in semantic_report and (
            not isinstance(semantic_report["regions"], list)
            or any(
                not isinstance(region, dict)
                or not isinstance(region.get("ocr_overlap_hints", []), list)
                or any(not isinstance(hint, dict) for hint in region.get("ocr_overlap_hints", []))
                for region in semantic_report["regions"]
            )
        ):
            raise ValueError("Project semantic regions are invalid.")
        labels = snapshot.get("reviewed_labels", [])
        if not isinstance(labels, list) or len(labels) > 200:
            raise ValueError("Project reviewed labels are invalid or exceed 200 entries.")
        if labels and analysis_path is None:
            raise ValueError("Project labels require a normalized raster analysis image.")
        if analysis_path is not None:
            with Image.open(analysis_path) as image:
                width, height = image.size
            normalized_labels = []
            for index, item in enumerate(labels):
                if (
                    not isinstance(item, dict) or not isinstance(item.get("text"), str)
                    or not isinstance(item.get("accepted", True), bool)
                    or not isinstance(item.get("source", "ocr"), str)
                    or item.get("source", "ocr") not in {"ocr", "manual"}
                    or (item.get("region_id") is not None and not isinstance(item.get("region_id"), str))
                    or any(
                        isinstance(item.get(key), bool) or not isinstance(item.get(key), (int, float))
                        for key in ("x", "y", "width", "height")
                    )
                    or (item.get("confidence") is not None and (
                        isinstance(item["confidence"], bool)
                        or not isinstance(item["confidence"], (int, float))
                    ))
                ):
                    raise ValueError(f"Project label {index + 1} is invalid.")
                normalized = validate_label(
                    **{key: item.get(key) for key in ("text", "x", "y", "width", "height")},
                    image_width=width,
                    image_height=height,
                    confidence=item.get("confidence"),
                    accepted=item.get("accepted", True),
                    region_id=item.get("region_id"),
                    source=item.get("source", "ocr"),
                )
                for key in ("id", "ueb_grade", "ueb_table", "ueb_unicode", "braille_ascii", "quad"):
                    if key in item:
                        value = item[key]
                        if key == "ueb_grade" and (
                            isinstance(value, bool) or value not in (1, 2)
                        ):
                            raise ValueError("Project label contains an unsupported UEB grade.")
                        if key == "ueb_table" and (
                            not isinstance(value, str) or value not in {"en-ueb-g1.ctb", "en-ueb-g2.ctb"}
                        ):
                            raise ValueError("Project label contains an unsupported UEB table.")
                        if key in {"id", "ueb_table", "ueb_unicode", "braille_ascii"} and (
                            not isinstance(value, str) or len(value) > 2000
                        ):
                            raise ValueError(f"Project label field {key!r} is invalid.")
                        if key == "ueb_unicode" and any(
                            not ("\u2800" <= char <= "\u28ff" or char.isspace()) for char in value
                        ):
                            raise ValueError("Project UEB translation contains non-Braille characters.")
                        if key == "braille_ascii" and any(not 32 <= ord(char) <= 126 for char in value):
                            raise ValueError("Project Braille ASCII translation contains invalid characters.")
                        normalized[key] = value
                normalized_labels.append(normalized)
            labels = normalized_labels

        prompts = snapshot.get("manual_prompts", [])
        if not isinstance(prompts, list) or len(prompts) > 500:
            raise ValueError("Project manual prompts are invalid or exceed 500 entries.")
        if prompts and analysis_path is None:
            raise ValueError("Project manual prompts require a normalized raster image.")
        normalized_prompts = []
        if analysis_path is not None:
            with Image.open(analysis_path) as image:
                width, height = image.size
            for item in prompts:
                if (
                    not isinstance(item, dict) or not isinstance(item.get("kind"), str)
                    or item.get("kind") not in {"positive", "negative", "box"}
                ):
                    raise ValueError("Project contains an invalid manual segmentation prompt.")
                region = item.get("region")
                if not isinstance(region, str) or not region.strip() or len(region) > 120:
                    raise ValueError("Project prompt region names must contain 1–120 characters.")
                keys = ("x1", "y1", "x2", "y2") if item["kind"] == "box" else ("x", "y")
                try:
                    raw_coords = [item[key] for key in keys]
                    if any(
                        isinstance(value, bool) or not isinstance(value, (int, float))
                        for value in raw_coords
                    ):
                        raise ValueError("Project prompt coordinates must be numeric pixels.")
                    coords = [float(value) for value in raw_coords]
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError("Project prompt coordinates are invalid.") from exc
                if not all(value.is_integer() for value in coords):
                    raise ValueError("Project prompt coordinates must be integer pixels.")
                if item["kind"] == "box":
                    x1, y1, x2, y2 = coords
                    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
                        raise ValueError("Project prompt box lies outside the normalized image.")
                    normalized_prompts.append({"kind": "box", "region": region.strip(),
                                                "x1": int(x1), "y1": int(y1), "x2": int(x2), "y2": int(y2)})
                else:
                    x, y = coords
                    if not (0 <= x < width and 0 <= y < height):
                        raise ValueError("Project prompt point lies outside the normalized image.")
                    normalized_prompts.append({"kind": item["kind"], "region": region.strip(),
                                                "x": int(x), "y": int(y)})
        prompts = normalized_prompts

        mask_labels = snapshot.get("mask_labels", [])
        initial_labels = snapshot.get("mask_initial_labels", [])
        if (
            not isinstance(mask_labels, list) or not isinstance(initial_labels, list)
            or len(mask_labels) > 200 or len(initial_labels) > 200
            or any(not isinstance(item, dict) for item in [*mask_labels, *initial_labels])
        ):
            raise ValueError("Project mask labels are invalid or exceed 200 entries.")
        def clean_mask_labels(items: list[dict]) -> list[dict]:
            cleaned = []
            for item in items:
                label = dict(item)
                text = label.get("text", "")
                if not isinstance(text, str) or len(text) > 500:
                    raise ValueError("Project mask region labels must be strings of at most 500 characters.")
                label["text"] = text
                cleaned.append(label)
            return cleaned
        mask_labels = clean_mask_labels(mask_labels)
        initial_labels = clean_mask_labels(initial_labels)
        expected_size = None
        if analysis_path is not None:
            with Image.open(analysis_path) as image:
                expected_size = image.size
        mask_refs = snapshot.get("mask_refs", [])
        masks = _decode_mask_refs(mask_refs, assets, expected_size)
        initial_masks = _decode_mask_refs(snapshot.get("mask_initial_refs", []), assets, expected_size)
        if len(masks) != len(mask_labels) or len(initial_masks) != len(initial_labels):
            raise ValueError("Project mask counts do not match their region labels.")
        if expected_size is None and (masks or initial_masks):
            raise ValueError("Project masks require a normalized raster analysis image.")
        # The archive's revision snapshots provide durable rollback. The short-lived
        # in-editor mask undo stack is intentionally reset when a project is restored.
        mask_history = []

        iteration = snapshot.get("iteration", 0)
        if isinstance(iteration, bool) or not isinstance(iteration, int) or not 0 <= iteration <= 100000:
            raise ValueError("Project generation iteration is invalid.")
        generation_provenance = snapshot.get("generation_provenance")
        if generation_provenance is not None and (
            not isinstance(generation_provenance, dict)
            or generation_provenance.get("route") not in {"llm", "slimsam"}
            or not isinstance(generation_provenance.get("generated_at"), str)
            or len(generation_provenance["generated_at"]) > 64
            or any(
                generation_provenance.get(key) is not None
                and (not isinstance(generation_provenance[key], str) or len(generation_provenance[key]) > 256)
                for key in ("provider", "model")
            )
        ):
            raise ValueError("Project generation provenance is invalid.")
        grade = snapshot.get("ueb_grade", 1)
        if isinstance(grade, bool) or not isinstance(grade, int) or grade not in (1, 2):
            raise ValueError("Project UEB grade must be 1 or 2.")
        metadata = snapshot.get("companion_metadata", {})
        metadata_keys = {"title", "overview", "long_description", "reading_order", "key_entries", "tactile_conventions"}
        if not isinstance(metadata, dict) or set(metadata) != metadata_keys:
            raise ValueError("Project accessible companion metadata is incomplete.")
        archived_companion_ref = snapshot.get("companion_document_asset")
        if archived_companion_ref is not None and (
            not isinstance(archived_companion_ref, str) or archived_companion_ref not in assets
            or len(assets[archived_companion_ref]) > 5_000_000
        ):
            raise ValueError("Project accessible companion document asset is invalid.")
        limits = {"title": 200, "overview": 4000, "long_description": 20000,
                  "reading_order": 20000, "key_entries": 20000, "tactile_conventions": 20000}
        if any(not isinstance(metadata[key], str) or len(metadata[key]) > limit for key, limit in limits.items()):
            raise ValueError("Project accessible companion metadata contains invalid text.")
        for key in ("initial_instructions", "refinement_instructions", "prompt_preview"):
            value = snapshot.get(key, "")
            limit = 60000 if key == "prompt_preview" else 20000
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError(f"Project {key.replace('_', ' ')} is invalid.")
        def read_text_asset(reference_key: str, label: str, limit: int) -> str | None:
            reference = snapshot.get(reference_key)
            if reference is None:
                return None
            if not isinstance(reference, str) or reference not in assets:
                raise ValueError(f"Project {label} asset reference is invalid.")
            content = assets[reference]
            if len(content) > limit:
                raise ValueError(f"Project {label} exceeds its size limit.")
            try:
                return content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError(f"Project {label} is not UTF-8 text.") from exc

        svg = read_text_asset("svg_asset", "SVG", 50_000_000)
        if svg is not None:
            validate_svg_safety(svg)
        geometry_initial = read_text_asset("geometry_initial_asset", "geometry baseline", 50_000_000)
        if geometry_initial is not None:
            validate_svg_safety(geometry_initial)
        selected_geometry = snapshot.get("geometry_selected_id")
        if selected_geometry is not None and (
            not isinstance(selected_geometry, str) or len(selected_geometry) > 200
        ):
            raise ValueError("Project selected geometry ID is invalid.")
        history_refs = snapshot.get("geometry_history_assets", [])
        if not isinstance(history_refs, list) or len(history_refs) > 30:
            raise ValueError("Project geometry history is invalid.")
        geometry_history = []
        for reference in history_refs:
            if not isinstance(reference, str) or reference not in assets:
                raise ValueError("Project geometry history asset reference is invalid.")
            try:
                previous_svg = assets[reference].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("Project geometry history contains non-UTF-8 SVG.") from exc
            if len(assets[reference]) > 50_000_000:
                raise ValueError("Project geometry history SVG exceeds the 50 MB limit.")
            validate_svg_safety(previous_svg)
            geometry_history.append(previous_svg)
        if svg is None and (geometry_initial is not None or geometry_history):
            raise ValueError("Project geometry history requires a current SVG.")

        companion = read_text_asset("companion_asset", "UEB worksheet", 5_000_000)
        batch_entries = snapshot.get("batch_pages", [])
        if not isinstance(batch_entries, list) or len(batch_entries) > 500:
            raise ValueError("Project batch page list is invalid or exceeds 500 pages.")
        restored_batch_pages = []
        batch_asset_bytes = 0
        for index, item in enumerate(batch_entries):
            if not isinstance(item, dict):
                raise TypeError("Project batch page metadata must be an object.")
            source_ref = item.get("source_asset")
            batch_source_name = item.get("source_name")
            page_name = item.get("page_name")
            page_index = item.get("page_index")
            width, height = item.get("width"), item.get("height")
            page_settings = item.get("settings", {})
            if (
                not isinstance(source_ref, str) or source_ref not in assets
                or not isinstance(batch_source_name, str) or not batch_source_name
                or Path(batch_source_name).name != batch_source_name or len(batch_source_name) > 255
                or not isinstance(page_name, str) or not page_name
                or Path(page_name).name != page_name or len(page_name) > 255
                or isinstance(page_index, bool) or not isinstance(page_index, int)
                or not 0 <= page_index < 100
                or any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in (width, height))
                or width * height > 40_000_000 or not isinstance(page_settings, dict) or len(page_settings) > 100
            ):
                raise ValueError("Project batch page metadata or source reference is invalid.")
            source_bytes = assets[source_ref]
            batch_asset_bytes += len(source_bytes)
            if batch_asset_bytes > 150_000_000:
                raise ValueError("Project batch assets exceed the 150 MB persistence limit.")
            try:
                with Image.open(io.BytesIO(source_bytes)) as image:
                    if image.format != "PNG" or image.size != (width, height):
                        raise ValueError("Project batch page source must be a matching PNG.")
                    image.verify()
            except (OSError, Image.DecompressionBombError) as exc:
                raise ValueError(f"Project batch page source is invalid: {exc}") from exc
            page_settings = build_output_config(
                paper_size=page_settings.get("paper_size", "letter"),
                device_profile=page_settings.get("device_profile", "swell"),
                index_braille_size_mm=page_settings.get("index_braille_size_mm") or 2.5,
                viewplus_braille_standard=page_settings.get("viewplus_braille_standard") or "American Library of Congress",
                margin_x_mm=page_settings.get("page_margin_x_mm"),
                margin_y_mm=page_settings.get("page_margin_y_mm"),
                calibration_scale_x_pct=page_settings.get("calibration_scale_x_pct", 100),
                calibration_scale_y_pct=page_settings.get("calibration_scale_y_pct", 100),
                calibration_offset_x_mm=page_settings.get("calibration_offset_x_mm", 0),
                calibration_offset_y_mm=page_settings.get("calibration_offset_y_mm", 0),
                minimum_feature_spacing_mm=page_settings.get("minimum_feature_spacing_mm"),
                braille_dot_pitch_mm=page_settings.get("braille_dot_pitch_mm", 2.5),
                braille_dot_radius_mm=page_settings.get("braille_dot_radius_mm", 0.72),
                braille_cell_pitch_mm=page_settings.get("braille_cell_pitch_mm", 6.2),
            )
            batch_source_path = work_dir / f"project-batch-{index:03d}.png"
            batch_source_path.write_bytes(source_bytes)
            svg_ref = item.get("svg_asset")
            batch_svg = None
            if svg_ref is not None:
                if not isinstance(svg_ref, str) or svg_ref not in assets or len(assets[svg_ref]) > 50_000_000:
                    raise ValueError("Project batch SVG reference is invalid or oversized.")
                batch_asset_bytes += len(assets[svg_ref])
                if batch_asset_bytes > 150_000_000:
                    raise ValueError("Project batch assets exceed the 150 MB persistence limit.")
                try:
                    batch_svg = assets[svg_ref].decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValueError("Project batch SVG is not UTF-8.") from exc
                validate_svg_safety(batch_svg)
            archived_valid_flag = item.get("svg_valid", False)
            parity_clear = item.get("parity_clear", False)
            iteration_value = item.get("iteration", 0)
            provenance_value = item.get("provenance")
            if (
                not isinstance(archived_valid_flag, bool) or not isinstance(parity_clear, bool)
                or isinstance(iteration_value, bool) or not isinstance(iteration_value, int)
                or not 0 <= iteration_value <= 100000
                or (provenance_value is not None and not isinstance(provenance_value, dict))
            ):
                raise ValueError("Project batch result metadata is invalid.")
            if batch_svg is not None:
                batch_report = validate_tactile_svg(
                    batch_svg, svg_name=f"restored-batch-{index + 1}.svg",
                    standards=json.loads(GUIDANCE.read_text(encoding="utf-8")),
                    output_config=page_settings,
                )
                valid_flag = archived_valid_flag and batch_report.valid
            else:
                valid_flag = False
            restored_batch_pages.append({
                "source_name": batch_source_name, "page_index": page_index, "page_name": page_name,
                "width": width, "height": height, "source_path": batch_source_path,
                "analysis_path": batch_source_path, "preview_path": None, "report": {},
                "analysis_complete": False, "settings": page_settings,
                "result": {"svg": batch_svg, "svg_valid": valid_flag, "parity_clear": parity_clear,
                           "iteration": iteration_value, "provenance": provenance_value},
            })
        batch_errors = snapshot.get("batch_errors", [])
        batch_document_count = snapshot.get(
            "batch_document_count", len({page["source_name"] for page in restored_batch_pages})
        )
        batch_source_bytes = snapshot.get(
            "batch_source_bytes", sum(Path(page["source_path"]).stat().st_size for page in restored_batch_pages)
        )
        if (
            not isinstance(batch_errors, list) or len(batch_errors) > 100
            or any(not isinstance(value, str) or len(value) > 1000 for value in batch_errors)
            or isinstance(batch_document_count, bool) or not isinstance(batch_document_count, int)
            or not 0 <= batch_document_count <= MAX_BATCH_DOCUMENTS
            or isinstance(batch_source_bytes, bool) or not isinstance(batch_source_bytes, int)
            or not 0 <= batch_source_bytes <= MAX_BATCH_SOURCE_BYTES
        ):
            raise ValueError("Project batch metadata or errors are invalid.")

        source_path = work_dir / ("project-source" + Path(source_name).suffix.lower())
        source_path.write_bytes(raw)
        state.update(
            original=source_path, name=source_name, iteration=iteration, svg=svg,
            svg_valid=False, analysis_report=report, analysis_preview=preview_path,
            analysis_image=analysis_path, preprocessing=False, reviewed_labels=labels,
            manual_prompts=prompts, mask_labels=mask_labels, mask_masks=masks,
            mask_initial=initial_masks, mask_initial_labels=initial_labels,
            mask_history=mask_history, geometry_initial_svg=geometry_initial,
            geometry_history=geometry_history, geometry_selected_id=selected_geometry,
            ueb_grade=grade, companion=companion,
            companion_document=None, companion_document_issues=[], companion_parity_issues=[],
            companion_metadata=metadata, generation_provenance=generation_provenance,
            batch_pages=restored_batch_pages, batch_errors=batch_errors, active_batch_index=None,
            batch_document_count=batch_document_count,
            batch_source_bytes=batch_source_bytes,
            batch_total_pixels=sum(page["width"] * page["height"] for page in restored_batch_pages),
        )
        render_batch_pages()
        paper_size.value = output_config["paper_size"]
        device_profile.value = output_config["device_profile"]
        index_braille_size.value = output_config["index_braille_size_mm"] or 2.5
        viewplus_braille_standard.value = output_config["viewplus_braille_standard"] or "American Library of Congress"
        margin_x.value = output_config["page_margin_x_mm"]
        margin_y.value = output_config["page_margin_y_mm"]
        calibration_scale_x.value = output_config["calibration_scale_x_pct"]
        calibration_scale_y.value = output_config["calibration_scale_y_pct"]
        calibration_offset_x.value = output_config["calibration_offset_x_mm"]
        calibration_offset_y.value = output_config["calibration_offset_y_mm"]
        minimum_feature_spacing.value = output_config["minimum_feature_spacing_mm"]
        braille_dot_pitch.value = output_config["braille_dot_pitch_mm"]
        braille_dot_radius.value = output_config["braille_dot_radius_mm"]
        index_braille_size.set_visibility(output_config["device_profile"] == "index_basic_d_v5")
        viewplus_braille_standard.set_visibility(output_config["device_profile"] == "viewplus_delta")
        initial.value = snapshot.get("initial_instructions", "")
        feedback.value = snapshot.get("refinement_instructions", "")
        prompt_preview.value = snapshot.get("prompt_preview", "")

        show_original(source_path)
        render_manual_prompts()
        show_analysis()
        render_mask_editor()
        if svg is not None:
            guidance = json.loads(GUIDANCE.read_text(encoding="utf-8"))
            state["svg_valid"] = False
            refresh_accessible_companion_document(svg, figure_number=max(1, iteration))
            report = validate_tactile_svg(
                svg, svg_name=f"restored-project-{iteration}.svg", standards=guidance,
                companion_text=state["companion_document"] or state["companion"],
                output_config=output_config,
            )
            state["svg_valid"] = report.valid
            refresh_accessible_companion_document(svg, figure_number=max(1, iteration))
            show_svg(svg)
            validation.clear()
            with validation:
                ui.label("Restored project validation").classes("text-subtitle1")
                ui.badge("No detected errors" if report.valid else "Errors detected",
                         color="positive" if report.valid else "negative")
                ui.label(f"{report.error_count} errors · {report.warning_count} warnings")
                ui.code(json.dumps(report.to_dict(), indent=2), language="json").classes("w-full")
        else:
            state["svg_valid"] = False
            output_frame.clear()
            validation.clear()
        for control, key in (
            (companion_title_input, "title"), (companion_overview_input, "overview"),
            (companion_long_description_input, "long_description"),
            (companion_reading_order_input, "reading_order"),
            (companion_key_input, "key_entries"), (companion_conventions_input, "tactile_conventions"),
        ):
            control.value = metadata[key]
        if state["companion"]:
            companion_button.enable()
        else:
            companion_button.disable()
        if svg is not None and can_download_svg(svg, state["svg_valid"]) and not state["companion_parity_issues"]:
            download_button.enable()
        else:
            download_button.disable()
        if state["companion_document"] and not state["companion_document_issues"] and state["svg_valid"]:
            companion_document_button.enable()
        else:
            companion_document_button.disable()
        if svg is not None:
            refine_button.enable()
        else:
            refine_button.disable()
        generate_button.enable()
        if analysis_path is not None:
            slimsam_button.enable()
            semantic_button.enable()
        else:
            slimsam_button.disable()
            semantic_button.disable()
        announce(f"Restored project {source_name} · iteration {iteration}. Revalidated the saved SVG before enabling downloads.")

    def refresh_project_revision_controls() -> None:
        if project_revision_select is None or restore_revision_button is None:
            return
        options = {
            str(index): f"{item.get('label', f'Revision {index + 1}')} · {item.get('created_at', '')}"
            for index, item in enumerate(state["project_revisions"])
        }
        project_revision_select.options = options
        project_revision_select.value = str(len(options) - 1) if options else None
        project_revision_select.update()
        if options:
            restore_revision_button.enable()
            project_revision_status.text = f"{len(options)} saved revision(s) available."
        else:
            restore_revision_button.disable()
            project_revision_status.text = "No project revisions saved yet."
        project_revision_status.update()

    async def save_project() -> None:
        if state["busy"] or state["preprocessing"] or state["semantic_busy"]:
            report_error("Wait for all processing to finish before saving a project.")
            return
        state["preprocessing"] = True
        generate_button.disable()
        slimsam_button.disable()
        semantic_button.disable()
        announce("Preparing a versioned project archive.")
        try:
            save_active_batch_page()
            project, assets = _capture_project_snapshot()
            revision_assets = {
                name: content for name, content in assets.items()
                if name.startswith(("mask_", "svg_", "companion_", "batch_"))
            }
            revision = new_revision(
                project, revision_assets,
                label=f"Iteration {state['iteration']} · {state['name']}",
            )
            revisions = [*state["project_revisions"], revision][-20:]
            archive = await asyncio.to_thread(build_project_archive, project, assets, revisions)
            if state["cleanup_pending"]:
                raise ClientDisconnected
            state["project_revisions"] = revisions
            state["project_shared_assets"] = {
                name: content for name, content in assets.items()
                if not name.startswith(("mask_", "svg_", "companion_"))
            }
            refresh_project_revision_controls()
            safe_stem = "".join(
                char if char.isalnum() or char in "._-" else "_"
                for char in Path(state["name"]).stem
            ).strip("._") or "tactile-project"
            filename = f"{safe_stem}.tactileproj"
            ui.download(archive, filename)
            announce(f"Saved project archive with {len(revisions)} revision(s) · {len(archive):,} bytes.")
        except ClientDisconnected:
            pass
        except (OSError, TypeError, ValueError, ProjectArchiveError) as exc:
            report_error(f"Project could not be saved: {exc}")
        finally:
            state["preprocessing"] = False
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            else:
                if state["original"] is not None:
                    generate_button.enable()
                else:
                    generate_button.disable()
                if state["analysis_image"] is not None:
                    slimsam_button.enable()
                    semantic_button.enable()
                else:
                    slimsam_button.disable()
                    semantic_button.disable()

    async def on_project_upload(event) -> None:
        if state["busy"] or state["preprocessing"] or state["semantic_busy"]:
            report_error("Wait for current processing to finish before loading a project.")
            return
        state["preprocessing"] = True
        generate_button.disable()
        slimsam_button.disable()
        semantic_button.disable()
        try:
            raw = await event.file.read()
            if state["cleanup_pending"]:
                raise ClientDisconnected
            loaded = await asyncio.to_thread(load_project_archive, raw)
            if state["cleanup_pending"]:
                raise ClientDisconnected
            shared_assets = {
                name: content for name, content in loaded["assets"].items()
                if not name.startswith(("mask_", "svg_", "companion_"))
            }
            _restore_project(loaded["project"], loaded["assets"])
            state["project_revisions"] = loaded["revisions"]
            state["project_shared_assets"] = shared_assets
            refresh_project_revision_controls()
            announce(f"Loaded project archive with {len(state['project_revisions'])} saved revision(s).")
        except ClientDisconnected:
            pass
        except (OSError, TypeError, ValueError, ProjectArchiveError) as exc:
            if not state["cleanup_pending"]:
                report_error(f"Project archive rejected: {exc}")
        finally:
            state["preprocessing"] = False
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            elif state["original"] is not None:
                generate_button.enable()
                if state["analysis_image"] is not None:
                    slimsam_button.enable()
                    semantic_button.enable()

    def restore_selected_revision() -> None:
        try:
            if state["busy"] or state["preprocessing"] or state["semantic_busy"]:
                raise ValueError("Wait for current processing to finish before restoring a revision.")
            if project_revision_select.value is None:
                raise ValueError("Load or save a project before restoring a revision.")
            index = int(project_revision_select.value)
            revision = state["project_revisions"][index]
            assets = {**state["project_shared_assets"], **revision["assets"]}
            _restore_project(revision["project"], assets)
            announce(f"Restored {revision.get('label', f'Revision {index + 1}')}. Save the project to record this as a new revision.")
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            report_error(f"Could not restore project revision: {exc}")

    def announce(message: str) -> None:
        if state["cleanup_pending"]:
            return
        status.text = message
        status.update()

    def report_error(message: str) -> None:
        if state["cleanup_pending"]:
            return
        error_status.text = message
        error_status.update()
        announce("An error needs attention. See the error message below the controls.")
        ui.notify(message, type="negative")

    def current_output_config() -> dict:
        return build_output_config(
            paper_size=paper_size.value,
            device_profile=device_profile.value,
            index_braille_size_mm=index_braille_size.value,
            viewplus_braille_standard=viewplus_braille_standard.value,
            margin_x_mm=margin_x.value,
            margin_y_mm=margin_y.value,
            calibration_scale_x_pct=calibration_scale_x.value,
            calibration_scale_y_pct=calibration_scale_y.value,
            calibration_offset_x_mm=calibration_offset_x.value,
            calibration_offset_y_mm=calibration_offset_y.value,
            minimum_feature_spacing_mm=minimum_feature_spacing.value,
            braille_dot_pitch_mm=braille_dot_pitch.value,
            braille_dot_radius_mm=braille_dot_radius.value,
        )

    async def log(message: str) -> None:
        if state["cleanup_pending"]:
            raise ClientDisconnected
        updated = (progress.text or "") + ("" if not progress.text else "\n") + str(message)
        progress.text = updated[-60000:]
        progress.update()
        await asyncio.sleep(0)
        if state["cleanup_pending"]:
            raise ClientDisconnected

    def show_original(path: Path) -> None:
        original_frame.clear()
        with original_frame:
            ui.label(state["name"]).classes("text-subtitle1")
            ui.image(data_uri(path)).props(
                'alt="Original uploaded source image; visual inspection is required."'
            ).classes("preview")

    def source_dimensions() -> tuple[int, int]:
        if state["analysis_image"] is None:
            raise ValueError("A normalized raster image is required for source-coordinate label editing.")
        with Image.open(state["analysis_image"]) as source:
            return source.size

    def edit_reviewed_label(index: int, **changes) -> None:
        try:
            width, height = source_dimensions()
            state["reviewed_labels"] = update_label(
                state["reviewed_labels"], index, changes,
                image_width=width, image_height=height,
            )
            if "text" in changes or "accepted" in changes:
                preview = state.get("ueb_preview_labels", {}).get(index)
                if preview is not None:
                    preview.text = (
                        "UEB translation invalidated by a source-text or acceptance change. "
                        "Translate again before generation."
                    )
                    preview.update()
            refresh_companion_worksheet()
            invalidate_generated_output()
            announce(f"Updated label {index + 1}.")
        except (IndexError, OSError, ValueError) as exc:
            report_error(str(exc))
            show_analysis()

    def invalidate_generated_output() -> None:
        if state.get("svg") is not None:
            state["svg_valid"] = False
            download_button.disable()
            companion_document_button.disable()
            companion_document_status.text = (
                "Reviewed labels or UEB settings changed. Regenerate the SVG before exporting its companion document."
            )
            companion_document_status.update()
            announce("Reviewed labels or UEB settings changed. Regenerate the SVG before downloading.")

    def refresh_accessible_companion_document(
        svg: str | None = None, *, figure_number: int | None = None
    ) -> None:
        source_svg = svg if svg is not None else state.get("svg")
        if source_svg is None or state.get("name") is None:
            state["companion_document"] = None
            state["companion_document_issues"] = []
            state["companion_parity_issues"] = []
            companion_document_button.disable()
            companion_document_status.text = "Generate an SVG before preparing the accessible companion document."
            companion_document_status.update()
            return
        metadata = state["companion_metadata"]
        labels = export_reviewed_labels(state["reviewed_labels"])
        number = figure_number or max(1, state["iteration"])
        state["companion_document"] = build_accessible_companion_document(
            source_name=state["name"],
            figure_number=number,
            svg=source_svg,
            labels=labels,
            ueb_grade=state["ueb_grade"],
            **metadata,
        )
        issues = validate_companion_content(
            svg=source_svg,
            labels=labels,
            **metadata,
        )
        state["companion_document_issues"] = issues
        state["companion_parity_issues"] = [
            issue for issue in issues
            if "not present in the SVG Braille label layer" in issue or "SVG XML is invalid" in issue
        ]
        if issues:
            companion_document_status.text = (
                f"Accessible companion document needs {len(issues)} correction(s): "
                + " ".join(issues)
            )
            companion_document_button.disable()
        elif not state.get("svg_valid") or state.get("svg") != source_svg:
            companion_document_status.text = (
                "The current SVG must pass structural validation before the companion document can be exported."
            )
            companion_document_button.disable()
        else:
            companion_document_status.text = (
                "Accessible companion document is complete; saved UEB labels match the SVG."
            )
            companion_document_button.enable()
        companion_document_status.update()

    def update_companion_metadata(key: str, value: str) -> None:
        if key not in state["companion_metadata"]:
            return
        state["companion_metadata"][key] = value or ""
        refresh_accessible_companion_document()

    def refresh_companion_worksheet() -> None:
        if state.get("name") is None:
            return
        if state.get("companion") is not None:
            state["companion"] = build_companion_worksheet(
                source_name=state["name"],
                figure_number=max(1, state["iteration"]),
                labels=export_reviewed_labels(state["reviewed_labels"]),
                ueb_grade=state["ueb_grade"],
            )
            companion_button.enable()
        refresh_accessible_companion_document()

    def change_ueb_grade(grade: int | str) -> None:
        try:
            if grade not in (1, 2, "1", "2"):
                raise ValueError("Select UEB Grade 1 or Grade 2.")
            state["ueb_grade"] = int(grade)
            for label in state["reviewed_labels"]:
                for key in ("ueb_grade", "ueb_table", "ueb_unicode", "braille_ascii"):
                    label.pop(key, None)
            refresh_companion_worksheet()
            invalidate_generated_output()
            show_analysis()
            announce(f"UEB grade changed to Grade {state['ueb_grade']}; prior translations were cleared.")
        except ValueError as exc:
            report_error(str(exc))

    def run_ueb_translation() -> None:
        try:
            accepted = [item for item in state["reviewed_labels"] if item.get("accepted", True)]
            if not accepted:
                raise ValueError("There are no accepted labels to translate. Review or add labels first.")
            state["reviewed_labels"] = translate_reviewed_labels(
                state["reviewed_labels"], state["ueb_grade"]
            )
            refresh_companion_worksheet()
            invalidate_generated_output()
            show_analysis()
            translated = sum(
                1 for item in state["reviewed_labels"]
                if item.get("accepted", True) and item.get("ueb_unicode")
            )
            announce(
                f"Translated {translated} accepted label(s) using UEB Grade {state['ueb_grade']}. "
                "Review every translation before production."
            )
        except (RuntimeError, ValueError) as exc:
            report_error(str(exc))

    def add_reviewed_label(label_data: dict) -> None:
        try:
            width, height = source_dimensions()
            state["reviewed_labels"] = add_label(
                state["reviewed_labels"],
                {**label_data, "accepted": True},
                image_width=width, image_height=height,
            )
            refresh_companion_worksheet()
            invalidate_generated_output()
            show_analysis()
            announce("Added a manual label. It will be included in generation unless excluded.")
        except (OSError, ValueError) as exc:
            report_error(str(exc))

    def delete_reviewed_label(index: int) -> None:
        try:
            state["reviewed_labels"] = remove_label(state["reviewed_labels"], index)
            refresh_companion_worksheet()
            invalidate_generated_output()
            show_analysis()
            announce(f"Removed label {index + 1}.")
        except IndexError as exc:
            report_error(str(exc))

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
            labels = state["reviewed_labels"]
            state["ueb_preview_labels"] = {}
            ui.label(
                f"Computer vision: {cv_status} · "
                f"Line segments: {len(cv_report.get('line_segments', []))} · "
                f"Contours: {len(cv_report.get('contours', []))} · "
                f"OCR: {ocr_status} · Candidate labels: {len(labels)}"
            ).props('role="status" aria-live="polite"')
            ui.label("Review, add, and correct text labels").classes("text-subtitle2")
            ui.label(
                "Coordinates are pixels in the normalized source image. OCR confidence is only an estimate. "
                "Manual labels are allowed even when OCR finds nothing."
            ).classes("text-caption")
            ui.label("Unified English Braille (UEB) translation").classes("text-subtitle2")
            ui.label(
                "Choose the transcription grade explicitly, then translate accepted labels. "
                "Liblouis provides a draft in Unicode Braille and Braille ASCII. Translation is not "
                "a substitute for qualified proofreading or BANA review."
            ).classes("text-caption")
            ui.select(
                options={1: "UEB Grade 1 — uncontracted", 2: "UEB Grade 2 — contracted"},
                value=state["ueb_grade"],
                label="UEB transcription grade",
                on_change=lambda event: change_ueb_grade(event.value),
            ).classes("w-full")
            ui.button(
                "Translate accepted labels to UEB",
                on_click=run_ueb_translation,
            ).props("color=secondary")
            semantic_regions = report.get("semantic", {}).get("regions", [])
            region_options = {"": "No region association"}
            region_options.update({
                str(region.get("id")): f"{region.get('id')}: {region.get('description', '')[:70]}"
                for region in semantic_regions if region.get("id")
            })
            if labels:
                for index, item in enumerate(labels):
                    with ui.card().classes("w-full"):
                        with ui.row().classes("w-full items-center"):
                            ui.label(
                                f"Label {index + 1} · "
                                + ("Manual" if item.get("source") == "manual" else f"OCR {item.get('confidence', '—')}%")
                            ).classes("text-subtitle2")
                            ui.space()
                            ui.checkbox(
                                "Include in generation",
                                value=item.get("accepted", True),
                                on_change=lambda event, i=index: edit_reviewed_label(i, accepted=event.value),
                            )
                            ui.button("Remove", on_click=lambda i=index: delete_reviewed_label(i)).props(
                                "flat dense color=negative"
                            )
                        ui.input(
                            label=f"Label {index + 1} text", value=item.get("text", ""),
                            on_change=lambda event, i=index: edit_reviewed_label(i, text=event.value),
                        ).classes("w-full")
                        with ui.row().classes("w-full"):
                            for coordinate in ("x", "y", "width", "height"):
                                ui.number(
                                    label=coordinate, value=item.get(coordinate, 0), min=0,
                                    on_change=lambda event, i=index, key=coordinate: edit_reviewed_label(
                                        i, **{key: event.value}
                                    ),
                                ).classes("grow")
                        ui.select(
                            options=region_options, value=item.get("region_id") or "",
                            label="Associated semantic region",
                            on_change=lambda event, i=index: edit_reviewed_label(i, region_id=event.value or None),
                        ).classes("w-full")
                        preview_text = (
                            f"UEB Grade {item['ueb_grade']} · {item.get('ueb_table', '')}\n"
                            f"Unicode Braille: {item['ueb_unicode']}\n"
                            f"Braille ASCII: {item.get('braille_ascii', '')}"
                            if item.get("ueb_unicode")
                            else "No UEB translation saved for this label."
                        )
                        preview = ui.label(preview_text).classes("text-body2 whitespace-pre-wrap")
                        state["ueb_preview_labels"][index] = preview
            else:
                ui.label("No OCR labels were detected. Add labels manually below.").classes("text-caption")
            if state["analysis_image"] is not None:
                with ui.expansion("Add a manual text label", value=not labels).classes("w-full"):
                    new_label_text = ui.input(
                        label="Manual label text",
                        placeholder="Enter text exactly as it appears in the figure",
                    ).classes("w-full")
                    source_width, source_height = source_dimensions()
                    with ui.row().classes("w-full"):
                        new_label_x = ui.number("X", value=0, min=0, max=source_width - 1).classes("grow")
                        new_label_y = ui.number("Y", value=0, min=0, max=source_height - 1).classes("grow")
                        new_label_width = ui.number(
                            "Width", value=min(100, source_width), min=1, max=source_width
                        ).classes("grow")
                        new_label_height = ui.number(
                            "Height", value=min(30, source_height), min=1, max=source_height
                        ).classes("grow")
                    new_label_region = ui.select(
                        options=region_options, value="", label="Associated semantic region"
                    ).classes("w-full")
                    ui.button(
                        "Add manual label",
                        on_click=lambda: add_reviewed_label({
                            "text": new_label_text.value,
                            "x": new_label_x.value,
                            "y": new_label_y.value,
                            "width": new_label_width.value,
                            "height": new_label_height.value,
                            "region_id": new_label_region.value or None,
                        }),
                    ).props("color=secondary")
            semantic = report.get("semantic", {})
            if semantic:
                ui.separator()
                ui.label("Semantic region suggestions (experimental)").classes("text-subtitle2")
                ui.label(semantic.get("message", "Unverified model output; verify against the source.")).classes("text-caption")
                for region in semantic.get("regions", []):
                    box = region.get("bbox", {})
                    ui.label(
                        f"{region.get('id', 'region')}: {region.get('description', '')} "
                        f"· box ({box.get('x', 0)}, {box.get('y', 0)}, "
                        f"{box.get('width', 0)} × {box.get('height', 0)} px)"
                    ).classes("text-body2")
                    for hint in region.get("ocr_overlap_hints", []):
                        ui.label(f"Possible OCR overlap: {hint.get('text', '')} — geometric hint only.").classes("text-caption")
                if not semantic.get("regions"):
                    ui.label("No semantic regions are available.").classes("text-caption")
            with ui.expansion("Review detailed analysis findings", value=False).classes("w-full"):
                ui.code(json.dumps(report, ensure_ascii=False, indent=2), language="json").classes("w-full")

    def render_geometry_editor() -> None:
        geometry_frame.clear()
        if not state["svg"]:
            with geometry_frame:
                ui.label("Generate an SVG to edit tactile geometry.").classes("text-caption")
            return
        try:
            elements = inspect_editable_elements(state["svg"])
        except ValueError as exc:
            with geometry_frame:
                ui.label(f"Geometry inspection unavailable: {exc}").classes("text-caption")
            return
        with geometry_frame:
            ui.label("Tactile geometry editor").classes("text-subtitle2")
            ui.label(
                "Select an identified line, point, or area. Edit SVG user-unit geometry and style, "
                "or apply incremental translation/scaling. Every edit is rechecked by the SVG safety "
                "and physical-output validators. Only visible primitive/path shapes are editable."
            ).classes("text-caption")
            if not elements:
                ui.label("No editable shapes were found in this SVG.").classes("text-caption")
                return
            options = {item["id"]: item["label"] for item in elements}
            if state["geometry_selected_id"] not in options:
                state["geometry_selected_id"] = elements[0]["id"]
            selected_id = state["geometry_selected_id"]
            selected = next(item for item in elements if item["id"] == selected_id)
            ui.select(
                options=options,
                value=selected_id,
                label="Tactile element",
                on_change=lambda event: select_geometry_element(event.value),
            ).classes("w-full")
            properties = selected["attributes"]
            if state.get("geometry_property") not in properties:
                state["geometry_property"] = next(
                    (name for name in properties if name in selected["values"]),
                    properties[0],
                )
            property_name = state["geometry_property"]
            ui.select(
                options=properties,
                value=property_name,
                label="Property to edit",
                on_change=lambda event: select_geometry_property(event.value),
            ).classes("w-full")
            geometry_value = ui.input(
                label=f"New {property_name} value",
                value=selected["values"].get(property_name, ""),
                placeholder="Enter a numeric value or hexadecimal color",
            ).classes("w-full")
            ui.label("Incremental placement and scale (SVG user units)").classes("text-caption")
            with ui.row().classes("w-full"):
                dx = ui.number("Translate X", value=0, step=0.5).classes("grow")
                dy = ui.number("Translate Y", value=0, step=0.5).classes("grow")
            with ui.row().classes("w-full"):
                sx = ui.number("Scale X", value=1, min=0.1, max=10, step=0.05).classes("grow")
                sy = ui.number("Scale Y", value=1, min=0.1, max=10, step=0.05).classes("grow")
            ui.button(
                "Apply geometry edit",
                on_click=lambda: apply_geometry_edit(
                    selected_id, property_name, geometry_value.value,
                    dx.value, dy.value, sx.value, sy.value,
                ),
            ).props("color=secondary")
            with ui.row().classes("w-full"):
                ui.button("Undo geometry edit", on_click=undo_geometry_edit).props("flat")
                ui.button("Reset geometry edits", on_click=reset_geometry_edits).props("flat")
            ui.label(
                f"{len(elements)} editable shapes · {len(state['geometry_history'])} undo step(s)"
            ).classes("text-caption")

    def select_geometry_element(element_id: str) -> None:
        state["geometry_selected_id"] = element_id
        state.pop("geometry_property", None)
        render_geometry_editor()

    def select_geometry_property(property_name: str) -> None:
        state["geometry_property"] = property_name
        render_geometry_editor()

    def render_geometry_validation(report) -> None:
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

    def apply_geometry_edit(
        element_id: str, property_name: str, value: Any,
        dx: float, dy: float, sx: float, sy: float,
    ) -> None:
        if not state["svg"] or state["busy"]:
            report_error("A completed SVG is required before editing geometry.")
            return
        try:
            changes = {property_name: value}
            if any((
                float(dx or 0) != 0,
                float(dy or 0) != 0,
                float(sx or 1) != 1,
                float(sy or 1) != 1,
            )):
                changes.update({
                    "translate_x": dx or 0, "translate_y": dy or 0,
                    "scale_x": sx or 1, "scale_y": sy or 1,
                })
            edited = edit_svg_element(state["svg"], element_id, changes)
            validate_svg_safety(edited)
            refresh_accessible_companion_document(edited)
            guidance = json.loads(GUIDANCE.read_text(encoding="utf-8"))
            report = validate_tactile_svg(
                edited,
                svg_name=f"geometry-edited-{state['iteration']}.svg",
                standards=guidance,
                companion_text=state["companion_document"] or state["companion"],
                output_config=current_output_config(),
            )
            state["geometry_history"].append(state["svg"])
            state["geometry_history"] = state["geometry_history"][-30:]
            state.update(svg=edited, svg_valid=report.valid)
            refresh_accessible_companion_document(edited)
            (work_dir / "geometry-edited.svg").write_text(edited, encoding="utf-8")
            show_svg(edited)
            render_geometry_validation(report)
            if can_download_svg(edited, report.valid) and not state["companion_parity_issues"]:
                download_button.enable()
            else:
                download_button.disable()
            announce("Geometry edit applied and structurally revalidated.")
            if not report.valid:
                report_error("The geometry edit introduced validation errors. Review the report; download remains disabled.")
        except (OSError, TypeError, ValueError) as exc:
            report_error(f"Geometry edit rejected: {exc}")

    def undo_geometry_edit() -> None:
        if not state["geometry_history"]:
            announce("No geometry edit is available to undo.")
            return
        previous = state["geometry_history"].pop()
        try:
            validate_svg_safety(previous)
            refresh_accessible_companion_document(previous)
            report = validate_tactile_svg(
                previous,
                svg_name=f"geometry-undo-{state['iteration']}.svg",
                standards=json.loads(GUIDANCE.read_text(encoding="utf-8")),
                companion_text=state["companion_document"] or state["companion"],
                output_config=current_output_config(),
            )
            state["svg"], state["svg_valid"] = previous, report.valid
            refresh_accessible_companion_document(previous)
            show_svg(previous)
            render_geometry_validation(report)
            if can_download_svg(previous, report.valid) and not state["companion_parity_issues"]:
                download_button.enable()
            else:
                download_button.disable()
            announce("Undid the last geometry edit.")
        except (OSError, ValueError) as exc:
            report_error(f"Could not restore the previous geometry: {exc}")

    def reset_geometry_edits() -> None:
        baseline = state["geometry_initial_svg"]
        if not baseline or baseline == state["svg"]:
            announce("No geometry changes need resetting.")
            return
        try:
            validate_svg_safety(baseline)
            refresh_accessible_companion_document(baseline)
            report = validate_tactile_svg(
                baseline,
                svg_name=f"geometry-reset-{state['iteration']}.svg",
                standards=json.loads(GUIDANCE.read_text(encoding="utf-8")),
                companion_text=state["companion_document"] or state["companion"],
                output_config=current_output_config(),
            )
            state["svg"], state["svg_valid"] = baseline, report.valid
            refresh_accessible_companion_document(baseline)
            state["geometry_history"] = []
            show_svg(baseline)
            render_geometry_validation(report)
            if can_download_svg(baseline, report.valid) and not state["companion_parity_issues"]:
                download_button.enable()
            else:
                download_button.disable()
            announce("Geometry edits reset to the latest generated SVG.")
        except (OSError, ValueError) as exc:
            report_error(f"Could not reset geometry edits: {exc}")

    def show_svg(svg: str) -> None:
        output_frame.clear()
        encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        with output_frame:
            ui.label(f"Generated SVG · iteration {state['iteration']}").classes("text-subtitle1")
            ui.label("The SVG preview is visual-only. Use the accessible HTML companion document for the long description and reading order.").classes("text-caption")
            ui.html(
                f'<iframe class="preview" title="Generated tactile SVG" sandbox="" '
                f'src="data:image/svg+xml;base64,{encoded}"></iframe>'
            ).classes("w-full")
        render_geometry_editor()

    async def generate(instructions: str, refinement: bool = False) -> None:
        if state["busy"] or state["preprocessing"]:
            announce("Wait for the current processing step to finish.")
            return
        if state["original"] is None:
            report_error("Upload an image first.")
            return
        if refinement and state["svg"] is None:
            report_error("Generate an SVG before requesting a refinement.")
            return
        state["busy"] = True
        output_frame.props('aria-busy="true"')
        announce("Generating a new SVG." if not refinement else "Refining the current SVG against the original source.")
        error_status.text = ""
        error_status.update()
        generate_button.disable()
        slimsam_button.disable()
        semantic_button.disable()
        refine_button.disable()
        progress.text = ""
        progress.update()
        succeeded = False
        try:
            await log("Loading extracted JSON standards guidance…")
            guidance = GUIDANCE.read_text(encoding="utf-8")
            output_config = current_output_config()
            await log("STAGE: Preparing original source and local figure-analysis context…")
            svg = await generate_svg(
                guidance=guidance,
                original_path=state["original"],
                original_name=state["name"],
                previous_svg=state["svg"] if refinement else None,
                instructions=instructions,
                progress=log,
                analysis_report={
                    **state["analysis_report"],
                    "ocr": {
                        **state["analysis_report"].get("ocr", {}),
                        "labels": export_reviewed_labels(state["reviewed_labels"]),
                        "review_status": "human_reviewed",
                    },
                },
                analysis_preview_path=state["analysis_preview"],
                output_config=output_config,
                on_prompt=lambda value: set_prompt_preview(value),
            )
            if state["cleanup_pending"]:
                raise ClientDisconnected
            svg = apply_output_calibration(svg, output_config)
            svg = ensure_editable_ids(svg)
            await log("STAGE: Applied physical calibration and stable geometry IDs; running structural SVG validation…")
            validate_svg_safety(svg)
            state["companion"] = build_companion_worksheet(
                source_name=state["name"],
                figure_number=state["iteration"] + 1,
                labels=export_reviewed_labels(state["reviewed_labels"]),
                ueb_grade=state["ueb_grade"],
            )
            refresh_accessible_companion_document(svg, figure_number=state["iteration"] + 1)
            report = validate_tactile_svg(
                svg,
                svg_name=f"iteration-{state['iteration'] + 1}.svg",
                standards=json.loads(guidance),
                companion_text=state["companion_document"] or state["companion"],
                output_config=output_config,
            )
            state["iteration"] += 1
            state["svg"] = svg
            state["geometry_initial_svg"] = svg
            state["geometry_history"] = []
            state["geometry_selected_id"] = None
            state["svg_valid"] = report.valid
            state["generation_provenance"] = {
                "route": "llm", "provider": settings.provider, "model": settings.model,
                "generated_at": datetime.now(UTC).isoformat(),
            }
            refresh_accessible_companion_document(svg, figure_number=state["iteration"])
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
            if can_download_svg(state["svg"], state["svg_valid"]) and not state["companion_parity_issues"]:
                download_button.enable()
            else:
                download_button.disable()
                await log("WARNING: Structural validation errors block SVG download. Refine the candidate and validate again.")
            if state["companion"]:
                companion_button.enable()
            refine_button.enable()
            succeeded = True
            save_active_batch_page()
            await log("STAGE: SVG validation complete.")
            await log("COMPLETE: Generation finished. Structural checks are not BANA certification.")
        except ClientDisconnected:
            pass
        except Exception as exc:
            if not state["cleanup_pending"]:
                try:
                    await log(f"ERROR: {type(exc).__name__}: {exc}")
                    report_error("Generation failed. Check the processing log, then verify provider credentials and connectivity.")
                except ClientDisconnected:
                    pass
        finally:
            state["busy"] = False
            # Disconnect callbacks can make subsequent UI updates raise. Remove
            # deferred workspace data before touching any client-bound elements.
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            else:
                output_frame.props('aria-busy="false"')
                announce(operation_status_message(
                    "Generation", succeeded, state["svg"] is not None
                ))
                if succeeded:
                    status.text = (
                        f"Generation finished. Iteration {state['iteration']} is ready."
                        if state["svg_valid"]
                        else f"Generation finished with structural validation errors. Iteration {state['iteration']} is available for refinement; SVG download is disabled."
                    )
                    status.update()
                if state["original"] is not None and not state["preprocessing"]:
                    generate_button.enable()
                else:
                    generate_button.disable()
                if state["analysis_image"] is not None and not state["preprocessing"]:
                    slimsam_button.enable()
                    semantic_button.enable()
                else:
                    slimsam_button.disable()
                    semantic_button.disable()
                if state["svg"] is not None:
                    refine_button.enable()
                else:
                    refine_button.disable()
                if can_download_svg(state["svg"], state["svg_valid"]) and not state["companion_parity_issues"]:
                    download_button.enable()
                else:
                    download_button.disable()
    def render_manual_prompts() -> None:
        manual_prompt_list.clear()
        with manual_prompt_list:
            if not state["manual_prompts"]:
                ui.label("No manual prompts added. OCR-derived prompts remain available.").classes("text-caption")
            for index, prompt in enumerate(state["manual_prompts"]):
                if prompt["kind"] == "box":
                    detail = f"box ({prompt['x1']}, {prompt['y1']}) → ({prompt['x2']}, {prompt['y2']})"
                else:
                    detail = f"{prompt['kind']} point ({prompt['x']}, {prompt['y']})"
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label(f"{prompt['region']}: {detail}").classes("text-body2")
                    ui.button("Remove", on_click=lambda i=index: remove_manual_prompt(i)).props("flat dense color=negative")

    def remove_manual_prompt(index: int) -> None:
        if 0 <= index < len(state["manual_prompts"]):
            state["manual_prompts"].pop(index)
            render_manual_prompts()

    def add_manual_prompt() -> None:
        if state["analysis_image"] is None:
            report_error("Complete local preprocessing before adding source-coordinate prompts.")
            return
        region = (manual_region.value or "").strip()
        if not region:
            report_error("Enter a region name for the manual prompt.")
            return
        kind = manual_prompt_kind.value
        try:
            with Image.open(state["analysis_image"]) as source:
                width, height = source.size
            if kind == "box":
                x1, y1, x2, y2 = (round(value or 0) for value in (manual_x1.value, manual_y1.value, manual_x2.value, manual_y2.value))
                if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
                    raise ValueError(f"Box coordinates must be ordered and inside the {width} × {height} image.")
                prompt = {"kind": "box", "region": region, "x1": x1, "y1": y1, "x2": x2, "y2": y2}
            else:
                x, y = round(manual_x.value or 0), round(manual_y.value or 0)
                if not (0 <= x < width and 0 <= y < height):
                    raise ValueError(f"Point coordinates must be inside the {width} × {height} image.")
                prompt = {"kind": kind, "region": region, "x": x, "y": y}
            state["manual_prompts"].append(prompt)
            render_manual_prompts()
            announce(f"Added {kind} prompt for {region}.")
        except (OSError, ValueError) as exc:
            report_error(str(exc))

    def render_mask_editor() -> None:
        mask_editor_panel.clear()
        if not state["mask_masks"]:
            with mask_editor_panel:
                ui.label("Run SlimSAM to create editable masks.").classes("text-caption")
            mask_region_select.options = {}
            mask_region_select.update()
            return
        options = {str(i): f"{i + 1}. {label.get('text', f'Region {i + 1}')}" for i, label in enumerate(state["mask_labels"])}
        mask_region_select.options = options
        if str(mask_region_select.value) not in options:
            mask_region_select.value = next(iter(options))
        mask_region_select.update()
        preview_path = work_dir / "mask-preview.png"
        with Image.open(state["analysis_image"]) as source:
            render_mask_preview(source, state["mask_masks"]).save(preview_path, format="PNG")
        with mask_editor_panel:
            ui.label(f"{len(state['mask_masks'])} mask slots; {sum(mask is not None and bool(mask.any()) for mask in state['mask_masks'])} non-empty").props('role="status" aria-live="polite"')
            ui.image(data_uri(preview_path)).props('alt="Colored mask regions overlaid on the normalized source image."').classes("preview").style("height:320px")

    def save_mask_history() -> None:
        state["mask_history"].append((copy_masks(state["mask_masks"]), [dict(x) for x in state["mask_labels"]]))
        state["mask_history"] = state["mask_history"][-30:]

    def refresh_mask_svg() -> None:
        output_config = current_output_config()
        svg = render_slimsam_masks(state["analysis_image"], state["mask_labels"], state["mask_masks"], output_config)
        svg = apply_output_calibration(svg, output_config)
        svg = ensure_editable_ids(svg)
        validate_svg_safety(svg)
        refresh_accessible_companion_document(svg, figure_number=state["iteration"] + 1)
        report = validate_tactile_svg(svg, svg_name=f"slimsam-refined-{state['iteration'] + 1}.svg",
            standards=json.loads(GUIDANCE.read_text(encoding="utf-8")),
            companion_text=state["companion_document"] or state["companion"] or "", output_config=output_config)
        state["iteration"] += 1
        state["svg"], state["svg_valid"] = svg, report.valid
        refresh_accessible_companion_document(svg, figure_number=state["iteration"])
        state["geometry_initial_svg"] = svg
        state["geometry_history"] = []
        state["geometry_selected_id"] = None
        (work_dir / f"slimsam-refined-{state['iteration']}.svg").write_text(svg, encoding="utf-8")
        show_svg(svg)
        validation.clear()
        with validation:
            ui.label("Structural validation").classes("text-subtitle1").props('role="heading" aria-level="3"')
            ui.badge("No detected errors" if report.valid else "Errors detected", color="positive" if report.valid else "negative")
            ui.label(f"{report.error_count} errors; {report.warning_count} warnings")
            ui.code(json.dumps(report.to_dict(), indent=2), language="json").classes("w-full")
        if can_download_svg(svg, report.valid) and not state["companion_parity_issues"]:
            download_button.enable()
        else:
            download_button.disable()
        render_mask_editor()
        announce("Mask edit applied; SVG rebuilt and structurally validated.")

    def apply_mask_brush() -> None:
        try:
            index = int(mask_region_select.value)
            points = [(float(brush_x.value or 0), float(brush_y.value or 0)),
                      (float(brush_x2.value or brush_x.value or 0), float(brush_y2.value or brush_y.value or 0))]
            save_mask_history()
            state["mask_masks"][index] = paint_mask(state["mask_masks"][index], points,
                int(brush_radius.value or 1), value=brush_mode.value == "paint")
            refresh_mask_svg()
        except (ValueError, TypeError, IndexError) as exc:
            report_error(str(exc))

    def split_selected_mask() -> None:
        try:
            index = int(mask_region_select.value)
            components = split_mask(state["mask_masks"][index])
            save_mask_history()
            label = state["mask_labels"][index]
            state["mask_masks"][index:index + 1] = components
            state["mask_labels"][index:index + 1] = [
                {**label, "text": f"{label.get('text', 'Region')} · part {i + 1}"} for i in range(len(components))]
            refresh_mask_svg()
        except (ValueError, TypeError, IndexError) as exc:
            report_error(str(exc))

    def merge_selected_masks() -> None:
        try:
            indices = [int(x.strip()) - 1 for x in merge_indices.value.split(",") if x.strip()]
            merged = merge_masks(state["mask_masks"], indices)
            first = min(indices)
            label = {**state["mask_labels"][first], "text": " + ".join(state["mask_labels"][i].get("text", f"Region {i + 1}") for i in indices)}
            removed = set(indices) - {first}
            save_mask_history()
            state["mask_masks"] = merged
            state["mask_labels"] = [label if i == first else item for i, item in enumerate(state["mask_labels"]) if i not in removed]
            refresh_mask_svg()
        except (ValueError, TypeError, IndexError) as exc:
            report_error(str(exc))

    def undo_mask_edit() -> None:
        if not state["mask_history"]:
            announce("No mask edits to undo.")
            return
        state["mask_masks"], state["mask_labels"] = state["mask_history"].pop()
        refresh_mask_svg()

    def reset_mask_edits() -> None:
        if not state["mask_initial"]:
            announce("No initial masks are available.")
            return
        save_mask_history()
        state["mask_masks"] = copy_masks(state["mask_initial"])
        state["mask_labels"] = [dict(x) for x in state["mask_initial_labels"]]
        refresh_mask_svg()

    async def generate_slimsam() -> None:
        """Run the optional local segmentation route only after explicit button activation."""
        if state["busy"] or state["preprocessing"]:
            announce("Wait for the current processing step to finish.")
            return
        if state["analysis_image"] is None:
            report_error("SlimSAM requires a raster source and completed local preprocessing.")
            return
        state["busy"] = True
        output_frame.props('aria-busy="true"')
        announce("Running the explicitly requested SlimSAM conversion.")
        error_status.text = ""
        error_status.update()
        generate_button.disable()
        slimsam_button.disable()
        semantic_button.disable()
        refine_button.disable()
        progress.text = ""
        progress.update()
        succeeded = False
        try:
            await log("STAGE: Explicit SlimSAM conversion requested; loading the optional model now…")
            output_config = current_output_config()
            reviewed = export_reviewed_labels(state["reviewed_labels"])
            result = await asyncio.to_thread(
                generate_slimsam_svg,
                state["analysis_image"],
                state["analysis_report"],
                reviewed,
                output_config,
                state["manual_prompts"],
                True,
            )
            if state["cleanup_pending"]:
                raise ClientDisconnected
            state["mask_labels"] = result["labels"]
            state["mask_masks"] = copy_masks(result["masks"])
            state["mask_initial"] = copy_masks(result["masks"])
            state["mask_initial_labels"] = [dict(label) for label in result["labels"]]
            state["mask_history"] = []
            svg = apply_output_calibration(result["svg"], output_config)
            svg = ensure_editable_ids(svg)
            await log("STAGE: SlimSAM masks converted; physical calibration and stable geometry IDs applied.")
            validate_svg_safety(svg)
            guidance = json.loads(GUIDANCE.read_text(encoding="utf-8"))
            state["companion"] = build_companion_worksheet(
                source_name=state["name"],
                figure_number=state["iteration"] + 1,
                labels=[label for label in state["reviewed_labels"] if label.get("accepted") and label.get("text", "").strip()],
                ueb_grade=state["ueb_grade"],
            )
            refresh_accessible_companion_document(svg, figure_number=state["iteration"] + 1)
            report = validate_tactile_svg(
                svg,
                svg_name=f"slimsam-{state['iteration'] + 1}.svg",
                standards=guidance,
                companion_text=state["companion_document"] or state["companion"],
                output_config=output_config,
            )
            state["iteration"] += 1
            state["svg"] = svg
            state["geometry_initial_svg"] = svg
            state["geometry_history"] = []
            state["geometry_selected_id"] = None
            state["svg_valid"] = report.valid
            state["generation_provenance"] = {
                "route": "slimsam", "provider": None, "model": "SlimSAM",
                "generated_at": datetime.now(UTC).isoformat(),
            }
            refresh_accessible_companion_document(svg, figure_number=state["iteration"])
            (work_dir / f"slimsam-{state['iteration']}.svg").write_text(svg, encoding="utf-8")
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
            if can_download_svg(state["svg"], state["svg_valid"]) and not state["companion_parity_issues"]:
                download_button.enable()
            else:
                download_button.disable()
                await log("WARNING: Structural validation errors block SVG download. Refine the candidate and validate again.")
            companion_button.enable()
            refine_button.enable()
            render_mask_editor()
            succeeded = True
            save_active_batch_page()
            await log("COMPLETE: SlimSAM conversion finished. Verify every mask, print label, braille cell, and physical proof.")
        except ClientDisconnected:
            pass
        except Exception as exc:
            if not state["cleanup_pending"]:
                try:
                    await log(f"ERROR: {type(exc).__name__}: {exc}")
                    report_error("SlimSAM conversion failed. Check the processing log and model availability.")
                except ClientDisconnected:
                    pass
        finally:
            state["busy"] = False
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            else:
                output_frame.props('aria-busy="false"')
                announce(operation_status_message(
                    "SlimSAM conversion", succeeded, state["svg"] is not None
                ))
                if succeeded:
                    status.text = (
                        f"SlimSAM conversion finished. Iteration {state['iteration']} is ready."
                        if state["svg_valid"]
                        else f"SlimSAM conversion finished with structural validation errors. Iteration {state['iteration']} is available for refinement; SVG download is disabled."
                    )
                    status.update()
                if state["original"] is not None and not state["preprocessing"]:
                    generate_button.enable()
                if state["analysis_image"] is not None and not state["preprocessing"]:
                    slimsam_button.enable()
                    semantic_button.enable()
                if state["svg"] is not None:
                    refine_button.enable()
                if can_download_svg(state["svg"], state["svg_valid"]) and not state["companion_parity_issues"]:
                    download_button.enable()
                else:
                    download_button.disable()
    async def run_semantic() -> None:
        if state["busy"] or state["preprocessing"] or state["semantic_busy"]:
            announce("Wait for the current processing step to finish.")
            return
        if state["analysis_image"] is None:
            report_error("Local semantic analysis requires a raster source and completed preprocessing.")
            return
        state["semantic_busy"] = True
        state["preprocessing"] = True
        semantic_button.disable()
        generate_button.disable()
        slimsam_button.disable()
        try:
            await log("STAGE: Loading local Florence-2 model and describing diagram regions…")
            result = await asyncio.to_thread(
                analyze_semantics,
                state["analysis_image"],
                export_reviewed_labels(state["reviewed_labels"]),
            )
            if state["cleanup_pending"]:
                raise ClientDisconnected
            state["analysis_report"]["semantic"] = result
            show_analysis()
            await log(f"STAGE: Semantic analysis {result.get('status', 'finished')}.")
            announce(
                result.get("message")
                or f"Local semantic analysis finished with status: {result.get('status', 'unknown')}."
            )
        except ClientDisconnected:
            pass
        except Exception as exc:
            if state["cleanup_pending"]:
                return
            state["analysis_report"]["semantic"] = {
                "status": "unavailable", "regions": [], "review_required": True,
                "message": f"Local semantic analysis failed: {type(exc).__name__}: {exc}",
            }
            show_analysis()
            await log(f"WARNING: Semantic analysis unavailable ({type(exc).__name__}).")
            announce("Semantic analysis failed; the existing OCR and generation workflow remains available.")
        finally:
            state["semantic_busy"] = False
            state["preprocessing"] = False
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            else:
                # The client may disconnect while the worker thread is running.
                # Do not send component updates to a closed NiceGUI client.
                if state["original"] is not None:
                    generate_button.enable()
                if state["analysis_image"] is not None:
                    slimsam_button.enable()
                    semantic_button.enable()


    async def on_upload(event) -> None:
        if state["busy"] or state["preprocessing"]:
            announce("Wait for the current processing step to finish before replacing the source.")
            return
        # Claim the workspace before the first await (file.read); disconnect cleanup
        # must not remove it while an upload handler is still using it.
        state["preprocessing"] = True
        generate_button.disable()
        slimsam_button.disable()
        semantic_button.disable()
        try:
            suffix = Path(event.file.name).suffix.lower()
            if suffix not in ALLOWED_SUFFIXES:
                report_error("Supported formats: JPG, BMP, PNG, and SVG.")
                return
            raw = await event.file.read()
            if state["cleanup_pending"]:
                raise ClientDisconnected
            if len(raw) > MAX_UPLOAD_BYTES:
                report_error("The upload exceeds the 20 MB limit.")
                return
            if suffix == ".svg":
                try:
                    from defusedxml import ElementTree
                    from defusedxml.common import DefusedXmlException
                    ElementTree.fromstring(raw)
                    validate_svg_safety(raw.decode("utf-8"))
                except (ElementTree.ParseError, DefusedXmlException, UnicodeDecodeError, ValueError) as exc:
                    report_error(f"Invalid or unsafe SVG upload: {exc}")
                    return
            upload_error = validate_upload(raw, suffix)
            if upload_error:
                report_error(upload_error)
                announce("Upload rejected. See the upload error notification.")
                return
            path = work_dir / ("original" + suffix)
            path.write_bytes(raw)
            progress.text = ""
            progress.update()
            save_active_batch_page()
            state.update(
                original=path, name=event.file.name, svg=None, svg_valid=False, iteration=0,
                active_batch_index=None,
                analysis_report={}, analysis_preview=None, analysis_image=None,
                reviewed_labels=[], manual_prompts=[], companion=None,
                companion_document=None, companion_document_issues=[],
                companion_parity_issues=[], project_revisions=[], project_shared_assets={},
                companion_metadata={
                    "title": "", "overview": "", "long_description": "",
                    "reading_order": "", "key_entries": "", "tactile_conventions": "",
                },
                mask_labels=[], mask_masks=[], mask_initial=[], mask_initial_labels=[], mask_history=[],
                geometry_initial_svg=None, geometry_history=[], geometry_selected_id=None,
                ueb_grade=1, ueb_preview_labels={}, generation_provenance=None,
            )
            render_manual_prompts()
            show_original(path)
            announce(f"Loaded {Path(event.file.name).name}. Running local figure analysis.")
            error_status.text = ""
            error_status.update()
            output_frame.clear()
            validation.clear()
            download_button.disable()
            companion_button.disable()
            companion_document_button.disable()
            companion_document_status.text = "Complete the accessible companion document fields before export."
            companion_document_status.update()
            for control in (
                companion_title_input, companion_overview_input, companion_long_description_input,
                companion_reading_order_input, companion_key_input, companion_conventions_input,
            ):
                control.value = ""
            refresh_project_revision_controls()
            refine_button.disable()
            await log(f"STAGE: Source loaded ({len(raw):,} bytes); original retained unchanged.")
            await log("STAGE: Running local figure preprocessing…")
            try:
                result = await asyncio.to_thread(analyze_figure, path, work_dir / "analysis")
                if state["cleanup_pending"]:
                    raise ClientDisconnected
                state["analysis_report"] = result["report"]
                state["analysis_preview"] = result["preview_path"]
                state["analysis_image"] = result["normalized_path"]
                state["reviewed_labels"] = [{**label, "accepted": True} for label in result["report"].get("ocr", {}).get("labels", [])]
                show_analysis()
                announce("Local figure analysis completed. Review any OCR candidates before generation.")
                await log(
                    "STAGE: Local analysis "
                    + ("completed." if result["status"] == "complete" else "skipped for vector SVG input.")
                )
            except Exception as exc:
                if state["cleanup_pending"]:
                    raise ClientDisconnected
                state["analysis_report"] = {
                    "status": "unavailable",
                    "message": f"Local preprocessing could not complete: {type(exc).__name__}: {exc}",
                    "limitations": ["Generation can continue using the unchanged original source."],
                }
                state["analysis_preview"] = None
                state["analysis_image"] = None
                state["reviewed_labels"] = []
                show_analysis()
                await log(f"WARNING: Local preprocessing unavailable ({type(exc).__name__}); original remains usable.")
                announce("Upload accepted, but local preprocessing is unavailable. The original can still be used for generation.")
        except ClientDisconnected:
            pass
        finally:
            state["preprocessing"] = False
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            else:
                if state["original"] is not None:
                    generate_button.enable()
                else:
                    generate_button.disable()
                if state["analysis_image"] is not None:
                    slimsam_button.enable()
                    semantic_button.enable()
                else:
                    slimsam_button.disable()
                    semantic_button.disable()

    prompt_preview = None

    def save_active_batch_page() -> None:
        index = state.get("active_batch_index")
        if index is None or not (0 <= index < len(state["batch_pages"])):
            return
        page = state["batch_pages"][index]
        try:
            update_page_result(
                page, settings=current_output_config(), svg=state["svg"],
                svg_valid=state["svg_valid"], iteration=state["iteration"],
                provenance=state["generation_provenance"],
                parity_clear=not state["companion_parity_issues"],
            )
        except (TypeError, ValueError) as exc:
            report_error(f"Could not retain batch page result: {exc}")

    def render_batch_pages() -> None:
        if batch_page_select is None:
            return
        batch_page_select.options = {
            index: f"{index + 1}. {page['source_name']} — page {page['page_index'] + 1}"
            for index, page in enumerate(state["batch_pages"])
        }
        batch_page_select.update()
        if batch_page_status is not None:
            details = "\n".join(state["batch_errors"][-5:])
            batch_page_status.text = (
                f"{len(state['batch_pages'])} page(s) queued; "
                f"{len(state['batch_errors'])} document/page error(s)."
                + (f"\nRecent errors: {details}" if details else "")
            )
            batch_page_status.update()

    def apply_batch_page_settings(values: dict) -> None:
        if not isinstance(values, dict) or not values:
            return
        paper_size.value = values.get("paper_size", paper_size.value)
        device_profile.value = values.get("device_profile", device_profile.value)
        index_braille_size.value = values.get("index_braille_size_mm") or 2.5
        viewplus_braille_standard.value = values.get("viewplus_braille_standard") or "American Library of Congress"
        margin_x.value = values.get("page_margin_x_mm")
        margin_y.value = values.get("page_margin_y_mm")
        calibration_scale_x.value = values.get("calibration_scale_x_pct", 100)
        calibration_scale_y.value = values.get("calibration_scale_y_pct", 100)
        calibration_offset_x.value = values.get("calibration_offset_x_mm", 0)
        calibration_offset_y.value = values.get("calibration_offset_y_mm", 0)
        minimum_feature_spacing.value = values.get("minimum_feature_spacing_mm")
        braille_dot_pitch.value = values.get("braille_dot_pitch_mm", 2.5)
        braille_dot_radius.value = values.get("braille_dot_radius_mm", 0.72)
        index_braille_size.set_visibility(device_profile.value == "index_basic_d_v5")
        viewplus_braille_standard.set_visibility(device_profile.value == "viewplus_delta")

    async def on_batch_upload(event) -> None:
        async with batch_upload_lock:
            await process_batch_upload_event(event)

    async def process_batch_upload_event(event) -> None:
        if state["busy"] or state["preprocessing"]:
            announce("Wait for current processing to finish before adding batch documents.")
            return
        state["preprocessing"] = True
        generate_button.disable()
        slimsam_button.disable()
        semantic_button.disable()
        try:
            save_active_batch_page()
            filename = Path(event.file.name).name
            raw = await event.file.read()
            if state["cleanup_pending"]:
                raise ClientDisconnected
            if state["batch_document_count"] >= MAX_BATCH_DOCUMENTS:
                raise ValueError(f"A batch may contain at most {MAX_BATCH_DOCUMENTS} source documents.")
            if state["batch_source_bytes"] + len(raw) > MAX_BATCH_SOURCE_BYTES:
                raise ValueError(f"The combined batch exceeds the {MAX_BATCH_SOURCE_BYTES // 1_000_000} MB source-data limit.")
            expansion = expand_batch_documents([(filename, raw)])
            if len(state["batch_pages"]) + len(expansion.pages) > MAX_BATCH_PAGES:
                raise ValueError(f"A batch may contain at most {MAX_BATCH_PAGES} expanded pages.")
            added_pixels = sum(page.width * page.height for page in expansion.pages)
            if state["batch_total_pixels"] + added_pixels > MAX_BATCH_TOTAL_PIXELS:
                raise ValueError(f"A batch may contain at most {MAX_BATCH_TOTAL_PIXELS:,} decoded pixels.")
            state["batch_document_count"] += 1
            state["batch_source_bytes"] += len(raw)
            state["batch_total_pixels"] += added_pixels
            for error in expansion.errors:
                state["batch_errors"].append(f"{error.source_name}: {error.error}")
            for page in expansion.pages:
                page_number = len(state["batch_pages"])
                source_path = work_dir / f"batch-{page_number:03d}.png"
                source_path.write_bytes(page.png_bytes)
                analysis_path = preview_path = None
                report = {}
                analysis_complete = False
                try:
                    result = await asyncio.to_thread(
                        analyze_figure, source_path, work_dir / f"batch-analysis-{page_number:03d}"
                    )
                    if state["cleanup_pending"]:
                        raise ClientDisconnected
                    report = result["report"]
                    analysis_path = result["normalized_path"]
                    preview_path = result["preview_path"]
                    analysis_complete = True
                except ClientDisconnected:
                    raise
                except Exception as exc:
                    state["batch_errors"].append(
                        f"{filename}, page {page.page_index + 1}: local analysis unavailable "
                        f"({type(exc).__name__}: {exc})"
                    )
                state["batch_pages"].append({
                    "source_name": filename, "page_index": page.page_index, "page_name": page.name,
                    "width": page.width, "height": page.height, "source_path": source_path,
                    "analysis_path": analysis_path or source_path, "preview_path": preview_path,
                    "report": report, "analysis_complete": analysis_complete,
                    "settings": current_output_config(),
                    "result": {"svg": None, "svg_valid": False, "parity_clear": True,
                               "iteration": 0, "provenance": None},
                })
            render_batch_pages()
            announce(f"Added {len(expansion.pages)} page(s) from {filename} to the batch queue.")
        except ClientDisconnected:
            pass
        except Exception as exc:
            report_error(f"Batch upload failed: {type(exc).__name__}: {exc}")
        finally:
            state["preprocessing"] = False
            if state["cleanup_pending"]:
                shutil.rmtree(work_dir, ignore_errors=True)
            else:
                if state["original"] is not None:
                    generate_button.enable()
                if state["analysis_image"] is not None:
                    slimsam_button.enable()
                    semantic_button.enable()

    async def activate_batch_page(event) -> None:
        try:
            index = int(event.value)
        except (TypeError, ValueError):
            return
        if not 0 <= index < len(state["batch_pages"]):
            return
        if state["busy"] or state["preprocessing"]:
            announce("Wait for current processing to finish before switching batch pages.")
            return
        save_active_batch_page()
        page = state["batch_pages"][index]
        if not page.get("analysis_complete", False):
            state["preprocessing"] = True
            generate_button.disable()
            slimsam_button.disable()
            semantic_button.disable()
            try:
                analysis = await asyncio.to_thread(
                    analyze_figure, page["source_path"],
                    work_dir / f"batch-analysis-restored-{index:03d}",
                )
                if state["cleanup_pending"]:
                    raise ClientDisconnected
                page["analysis_path"] = analysis["normalized_path"]
                page["preview_path"] = analysis["preview_path"]
                page["report"] = analysis["report"]
                page["analysis_complete"] = True
            except ClientDisconnected:
                return
            except Exception as exc:
                page["analysis_path"] = page["source_path"]
                page["preview_path"] = None
                page["report"] = {
                    "status": "unavailable",
                    "message": f"Local preprocessing unavailable: {type(exc).__name__}: {exc}",
                }
                page["analysis_complete"] = True
                state["batch_errors"].append(
                    f"{page['source_name']}, page {page['page_index'] + 1}: {type(exc).__name__}: {exc}"
                )
            finally:
                state["preprocessing"] = False
                if state["cleanup_pending"]:
                    shutil.rmtree(work_dir, ignore_errors=True)
            render_batch_pages()
        result = page.get("result", {})
        state.update(
            original=page["source_path"], name=page["page_name"],
            analysis_image=page["analysis_path"], analysis_preview=page["preview_path"],
            analysis_report=page["report"],
            reviewed_labels=[
                {**label, "accepted": True}
                for label in page["report"].get("ocr", {}).get("labels", [])
            ],
            svg=result.get("svg"), svg_valid=result.get("svg_valid", False),
            iteration=result.get("iteration", 0), generation_provenance=result.get("provenance"),
            manual_prompts=[], companion=None, companion_document=None,
            companion_document_issues=[],
            companion_parity_issues=[] if result.get("parity_clear", False) else [
                "Restored batch SVG requires companion-document parity review before download."
            ],
            mask_labels=[], mask_masks=[], mask_initial=[], mask_initial_labels=[], mask_history=[],
            geometry_initial_svg=result.get("svg"), geometry_history=[], geometry_selected_id=None,
            active_batch_index=index,
        )
        apply_batch_page_settings(page.get("settings", {}))
        show_original(page["source_path"])
        show_analysis()
        if state["original"] is not None:
            generate_button.enable()
        if state["analysis_image"] is not None:
            slimsam_button.enable()
            semantic_button.enable()
        render_manual_prompts()
        output_frame.clear()
        validation.clear()
        if state["svg"] is not None:
            show_svg(state["svg"])
            refine_button.enable()
            if can_download_svg(state["svg"], state["svg_valid"]) and not state["companion_parity_issues"]:
                download_button.enable()
            else:
                download_button.disable()
        else:
            refine_button.disable()
            download_button.disable()
        announce(f"Activated batch item {index + 1} of {len(state['batch_pages'])}: {page['page_name']}.")


    def set_prompt_preview(value: str) -> None:
        if prompt_preview is not None and not state["cleanup_pending"]:
            prompt_preview.value = value
            prompt_preview.update()

    settings.validate()
    ui.link("Skip to main content", "#main-content").classes("skip-link").style(
        "color: var(--ctp-base) !important; background-color: var(--ctp-text) !important;"
    )
    with ui.header().classes("items-center justify-between"):
        ui.label("Tactile Graphics Studio").classes("text-h5 font-bold").props(
            'role="heading" aria-level="1"'
        )
        ui.label(f"{settings.provider.upper()} · {settings.model}").classes("text-caption")
    with ui.element("section").props('id="main-content" tabindex="-1" aria-label="Tactile graphics workspace"').classes(
        "w-full max-w-screen-2xl mx-auto p-4 gap-3"
    ):
        ui.label("Create, inspect, refine, and export tactile graphics").classes("text-subtitle1").props(
            'role="heading" aria-level="2"'
        )
        status = ui.label("Ready. Upload an original image to begin.").props(
            'role="status" aria-live="polite" aria-atomic="true"'
        ).classes("w-full")
        error_status = ui.label("").props(
            'role="alert" aria-live="assertive" aria-atomic="true"'
        ).classes("w-full text-negative")
        with ui.card().classes("w-full"):
            ui.label("Output page and device").classes("text-h6").props('role="heading" aria-level="2"')
            ui.label(
                "These settings apply to both LLM and SlimSAM output. The default is US Letter swell paper."
            ).classes("text-caption")
            with ui.row().classes("w-full items-start"):
                paper_size = ui.select(
                    options={
                        "letter": "US Letter / swell paper — 8.5 × 11 in",
                        "11_5x11": "11.5 × 11 in — embosser stock",
                    },
                    value="letter",
                    label="Paper size",
                ).classes("w-full md:w-1/3")
                index_braille_size = None
                viewplus_braille_standard = None

                def update_device_controls(event) -> None:
                    index_braille_size.set_visibility(event.value == "index_basic_d_v5")
                    viewplus_braille_standard.set_visibility(event.value == "viewplus_delta")

                device_profile = ui.select(
                    options={
                        "swell": "Swell-form / microcapsule paper",
                        "viewplus_delta": "ViewPlus Delta",
                        "index_basic_d_v5": "Index Basic-D V5",
                    },
                    value="swell",
                    label="Output device / spacing profile",
                    on_change=update_device_controls,
                ).classes("w-full md:w-1/3")
                index_braille_size = ui.select(
                    options=[2.2, 2.5, 3.2],
                    value=2.5,
                    label="Index braille font size (mm)",
                ).classes("w-full md:w-1/4")
                index_braille_size.set_visibility(False)
                viewplus_braille_standard = ui.select(
                    options=[
                        "American Library of Congress",
                        "American National Library of the Blind",
                        "Marburg Medium",
                        "Japanese Micro Braille",
                        "Korean Standard",
                    ],
                    value="American Library of Congress",
                    label="ViewPlus Braille spacing standard",
                ).classes("w-full md:w-1/4")
                viewplus_braille_standard.set_visibility(False)
            with ui.expansion("Manual physical calibration (optional)", value=False).classes("w-full"):
                ui.label(
                    "Measure a test output on the actual paper/device. Enter scale corrections and offsets here; "
                    "100% and 0 mm preserve nominal geometry. Scale and offsets are applied to the final SVG artwork; feature spacing is a generation target, not an automatic guarantee."
                ).classes("text-caption")
                with ui.row().classes("w-full items-start"):
                    margin_x = ui.number("Left/right safe margin (mm; blank = paper default)", value=None, min=0, max=100, step=0.1).classes("w-full md:w-1/4")
                    margin_y = ui.number("Top/bottom safe margin (mm; blank = paper default)", value=None, min=0, max=100, step=0.1).classes("w-full md:w-1/4")
                    calibration_scale_x = ui.number("Horizontal scale (%)", value=100, min=50, max=150, step=0.1).classes("w-full md:w-1/4")
                    calibration_scale_y = ui.number("Vertical scale (%)", value=100, min=50, max=150, step=0.1).classes("w-full md:w-1/4")
                with ui.row().classes("w-full items-start"):
                    calibration_offset_x = ui.number("Horizontal offset (mm)", value=0, min=-25, max=25, step=0.1).classes("w-full md:w-1/4")
                    calibration_offset_y = ui.number("Vertical offset (mm)", value=0, min=-25, max=25, step=0.1).classes("w-full md:w-1/4")
                    minimum_feature_spacing = ui.number("Target minimum feature spacing (mm; model guidance)", value=None, min=0.5, max=20, step=0.1).classes("w-full md:w-1/3")
                with ui.row().classes("w-full items-start"):
                    braille_dot_pitch = ui.number("Braille dot pitch (mm)", value=2.5, min=1.5, max=4, step=0.05).classes("w-full md:w-1/4")
                    braille_dot_radius = ui.number("Braille dot radius (mm)", value=0.72, min=0.3, max=1.5, step=0.02).classes("w-full md:w-1/4")
            ui.label(
                "Device profiles provide geometry guidance, not a printer driver. "
                "Confirm paper feed/form size, braille spacing, dot height, and minimum feature clearance "
                "in the embosser software, then test on the actual stock."
            ).classes("text-caption")
        with ui.row().classes("w-full items-start gap-4"):
            with ui.card().classes("w-full md:w-1/2"):
                ui.label("Original image").classes("text-h6").props('role="heading" aria-level="2"')
                ui.label("Visual preview only. The image content itself is not described to screen readers.").classes("text-caption")
                original_frame = ui.column().props(
                    'role="region" aria-label="Original source image preview"'
                ).classes("w-full")
                uploader = ui.upload(
                    on_upload=on_upload, auto_upload=True, max_file_size=MAX_UPLOAD_BYTES
                ).props(
                    'accept=".jpg,.jpeg,.bmp,.png,.svg" role="group" aria-label="Upload original image file"'
                ).classes("w-full")
                ui.button("Choose image file", color="primary").style(
                    "background-color: var(--ctp-blue) !important; color: #ffffff !important;"
                ).on(
                    "click",
                    js_handler=f"""() => {{
                        const root = getElement({uploader.id}).$refs.qRef.$el;
                        const input = root.querySelector('input[type="file"]');
                        if (input) input.click();
                    }}""",
                )
                with ui.expansion("Persistent project and revision history", value=False).classes("w-full"):
                    ui.label(
                        "Save the complete authoring session as a versioned .tactileproj archive. "
                        "Project files include the original source, local analysis, editable state, SVG, "
                        "companion document content, physical settings, and revision snapshots."
                    ).classes("text-caption")
                    ui.button(
                        "Save project archive",
                        on_click=save_project,
                    ).props("color=secondary")
                    project_uploader = ui.upload(
                        on_upload=on_project_upload,
                        auto_upload=True,
                        max_file_size=MAX_PROJECT_ARCHIVE_BYTES,
                    ).props(
                        'accept=".tactileproj,.zip" role="group" aria-label="Load tactile project archive"'
                    ).classes("w-full")
                    ui.button("Choose project archive", color="secondary").on(
                        "click",
                        js_handler=f"""() => {{
                            const root = getElement({project_uploader.id}).$refs.qRef.$el;
                            const input = root.querySelector('input[type="file"]');
                            if (input) input.click();
                        }}""",
                    )
                    project_revision_select = ui.select(
                        options={}, label="Saved project revision"
                    ).classes("w-full")
                    restore_revision_button = ui.button(
                        "Restore selected revision",
                        on_click=restore_selected_revision,
                    ).props("color=secondary")
                    restore_revision_button.disable()
                    project_revision_status = ui.label(
                        "Save or load a project to create a revision history."
                    ).props('role="status" aria-live="polite" aria-atomic="true"').classes("text-caption")
                ui.label("Multipage and batch documents (PDF, TIFF, WebP, and raster images)").classes("text-subtitle2")
                batch_uploader = ui.upload(
                    on_upload=on_batch_upload, auto_upload=True, multiple=True,
                    max_file_size=MAX_UPLOAD_BYTES,
                ).props(
                    'multiple accept=".jpg,.jpeg,.png,.bmp,.webp,.tif,.tiff,.pdf" '
                    'role="group" aria-label="Add multipage documents to batch queue"'
                ).classes("w-full")
                ui.button("Choose batch documents", color="secondary").on(
                    "click",
                    js_handler=f"""() => {{
                        const root = getElement({batch_uploader.id}).$refs.qRef.$el;
                        const input = root.querySelector('input[type="file"]');
                        if (input) input.click();
                    }}""",
                )
                batch_page_select = ui.select(
                    options={}, label="Batch page to edit or generate", on_change=activate_batch_page
                ).classes("w-full")
                batch_page_status = ui.label("No batch pages queued.").props(
                    'role="status" aria-live="polite" aria-atomic="true"'
                ).classes("text-caption")
                analysis_frame = ui.column().props(
                    'role="region" aria-label="Local figure analysis findings"'
                ).classes("w-full")
                initial = ui.textarea(
                    label="Initial instructions",
                    placeholder="Describe tactile simplification, audience, page size, or content priorities…",
                ).classes("w-full")
                with ui.expansion("Accessible companion document content", value=True).classes("w-full"):
                    ui.label(
                        "Complete these fields to export an accessible HTML companion document. "
                        "Use one reading-order step, key entry, or tactile convention per line. "
                        "Key entries use 'abbreviation: expanded meaning'."
                    ).classes("text-caption")
                    companion_title_input = ui.input(
                        "Companion document title",
                        value=state["companion_metadata"]["title"],
                        on_change=lambda event: update_companion_metadata("title", event.value),
                    ).classes("w-full")
                    companion_overview_input = ui.textarea(
                        "Overview",
                        value=state["companion_metadata"]["overview"],
                        placeholder="Summarize the figure and its purpose.",
                        on_change=lambda event: update_companion_metadata("overview", event.value),
                    ).classes("w-full")
                    companion_long_description_input = ui.textarea(
                        "Long description",
                        value=state["companion_metadata"]["long_description"],
                        placeholder="Describe the full spatial and informational content in prose.",
                        on_change=lambda event: update_companion_metadata("long_description", event.value),
                    ).props("rows=6").classes("w-full")
                    companion_reading_order_input = ui.textarea(
                        "Reading order (one step per line)",
                        value=state["companion_metadata"]["reading_order"],
                        placeholder="Start with the title area.\nExplore the central feature.\nContinue clockwise.",
                        on_change=lambda event: update_companion_metadata("reading_order", event.value),
                    ).classes("w-full")
                    companion_key_input = ui.textarea(
                        "Key and legend entries (one 'abbreviation: meaning' per line)",
                        value=state["companion_metadata"]["key_entries"],
                        placeholder="H: Heart\nL: Lung",
                        on_change=lambda event: update_companion_metadata("key_entries", event.value),
                    ).classes("w-full")
                    companion_conventions_input = ui.textarea(
                        "Tactile conventions (one per line)",
                        value=state["companion_metadata"]["tactile_conventions"],
                        placeholder="Solid raised line: primary boundary.\nDotted texture: secondary region.",
                        on_change=lambda event: update_companion_metadata("tactile_conventions", event.value),
                    ).classes("w-full")
                semantic_button = ui.button(
                    "Run local semantic region analysis", on_click=run_semantic
                ).props("color=secondary")
                semantic_button.disable()
                ui.label(
                    "Optional experimental Florence-2 analysis. Model weights are downloaded on first use and inference runs locally. Descriptions and OCR overlaps are unverified review suggestions; they never become labels automatically."
                ).classes("text-caption")
                generate_button = ui.button(
                    "Generate new SVG (LLM)", on_click=lambda: generate(initial.value)
                ).props("color=primary")
                generate_button.disable()
                slimsam_button = ui.button(
                    "Run SlimSAM Conversion",
                    on_click=generate_slimsam,
                ).props("color=secondary")
                slimsam_button.disable()
                ui.label(
                    "Optional local segmentation route. SlimSAM and its model weights are loaded only "
                    "after this button is pressed; it is never part of the default run."
                ).classes("text-caption")
                with ui.expansion("Manual SlimSAM prompts", value=False).classes("w-full"):
                    ui.label(
                        "Coordinates are pixels in the normalized source image. Add positive points inside a region, "
                        "negative points outside it, or one bounding box per named region. Manual prompts can be used "
                        "without OCR labels."
                    ).classes("text-caption")
                    manual_region = ui.input("Region name", value="Manual region").classes("w-full")
                    manual_prompt_kind = ui.select(
                        options={"positive": "Positive point", "negative": "Negative point", "box": "Bounding box"},
                        value="positive", label="Prompt type",
                    ).classes("w-full")
                    with ui.row().classes("w-full"):
                        manual_x = ui.number("Point X", value=0, min=0).classes("w-1/4")
                        manual_y = ui.number("Point Y", value=0, min=0).classes("w-1/4")
                    with ui.row().classes("w-full"):
                        manual_x1 = ui.number("Box X1", value=0, min=0).classes("w-1/4")
                        manual_y1 = ui.number("Box Y1", value=0, min=0).classes("w-1/4")
                        manual_x2 = ui.number("Box X2", value=20, min=0).classes("w-1/4")
                        manual_y2 = ui.number("Box Y2", value=20, min=0).classes("w-1/4")
                    ui.button("Add manual prompt", on_click=add_manual_prompt).props("color=secondary")
                    manual_prompt_list = ui.column().classes("w-full")
                    render_manual_prompts()
                with ui.expansion("Mask preview and refinement", value=False).classes("w-full"):
                    ui.label("Paint or erase using normalized source-image pixel coordinates. Split separates disconnected components; merge unions selected mask slots.").classes("text-caption")
                    mask_region_select = ui.select(options={}, label="Mask region").classes("w-full")
                    mask_editor_panel = ui.column().classes("w-full")
                    brush_mode = ui.select(options={"paint": "Paint foreground", "erase": "Erase foreground"}, value="paint", label="Brush action").classes("w-full")
                    with ui.row().classes("w-full"):
                        brush_x = ui.number("Start X", value=0, min=0).classes("w-1/5")
                        brush_y = ui.number("Start Y", value=0, min=0).classes("w-1/5")
                        brush_x2 = ui.number("End X", value=0, min=0).classes("w-1/5")
                        brush_y2 = ui.number("End Y", value=0, min=0).classes("w-1/5")
                        brush_radius = ui.number("Radius (px)", value=5, min=1, max=256).classes("w-1/5")
                    ui.button("Apply brush stroke", on_click=apply_mask_brush).props("color=secondary")
                    ui.button("Split selected mask", on_click=split_selected_mask).props("color=secondary")
                    merge_indices = ui.input("Mask numbers to merge (comma-separated, e.g. 1,2)").classes("w-full")
                    ui.button("Merge selected masks", on_click=merge_selected_masks).props("color=secondary")
                    with ui.row().classes("w-full"):
                        ui.button("Undo last edit", on_click=undo_mask_edit).props("color=secondary")
                        ui.button("Reset to SlimSAM masks", on_click=reset_mask_edits).props("color=secondary")
                    render_mask_editor()

            with ui.card().classes("w-full md:w-1/2"):
                ui.label("Generated result").classes("text-h6").props('role="heading" aria-level="2"')
                output_frame = ui.column().props(
                    'role="region" aria-label="Generated SVG preview" aria-busy="false"'
                ).classes("w-full")
                ui.label("No generated result yet.").classes("text-caption")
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
                companion_button = ui.button(
                    "Download UEB review worksheet (Markdown)",
                    on_click=lambda: ui.download(
                        state["companion"].encode("utf-8"),
                        "tactile-graphic-ueb-review.md",
                    ),
                ).props("color=secondary")
                companion_button.disable()
                companion_document_status = ui.label(
                    "Complete the accessible companion document fields before export."
                ).props('role="status" aria-live="polite" aria-atomic="true"').classes("w-full text-caption")
                companion_document_button = ui.button(
                    "Download accessible companion document (HTML)",
                    on_click=lambda: ui.download(
                        state["companion_document"].encode("utf-8"),
                        "tactile-graphic-companion.html",
                    ),
                ).props("color=secondary")
                companion_document_button.disable()
                validation = ui.column().props(
                    'role="region" aria-label="SVG structural validation report"'
                ).classes("w-full")
                geometry_frame = ui.column().props(
                    'role="region" aria-label="Tactile geometry editing controls"'
                ).classes("w-full")
        with ui.card().classes("w-full"):
            ui.label("LLM processing and feedback").classes("text-h6").props(
                'role="heading" aria-level="2"'
            )
            progress = ui.label("Waiting for a generation request…").classes("progress w-full").props(
                'role="log" aria-live="off" aria-relevant="additions text" '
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
ui.run(host=settings.host, port=settings.port, title="Tactile Graphics Studio", language="en-US", reload=False)
