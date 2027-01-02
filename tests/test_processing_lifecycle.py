from pathlib import Path

from app.lifecycle import operation_status_message


def test_failed_refinement_does_not_report_old_svg_as_success():
    assert operation_status_message("Generation", False, True) == (
        "Generation failed. The previous SVG is unchanged."
    )


def test_failed_initial_generation_reports_no_output():
    assert operation_status_message("Generation", False, False) == (
        "Generation failed; no SVG was produced."
    )


def test_successful_operation_reports_success():
    assert operation_status_message("SlimSAM conversion", True, True) == (
        "SlimSAM conversion finished successfully."
    )


def test_upload_claims_workspace_before_first_async_read_and_releases_in_finally():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    upload = source.split("    async def on_upload(event) -> None:", 1)[1]
    upload = upload.split("    prompt_preview = None", 1)[0]
    assert upload.index('state["preprocessing"] = True') < upload.index(
        "raw = await event.file.read()"
    )
    assert "finally:" in upload
    assert 'state["preprocessing"] = False' in upload
    assert 'if state["cleanup_pending"]:' in upload


def test_standard_generation_finalizer_honors_deferred_workspace_cleanup():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    generation = source.split("    async def generate(", 1)[1]
    generation = generation.split("    async def generate_slimsam", 1)[0]
    assert 'if state["cleanup_pending"]:' in generation
    assert "shutil.rmtree(work_dir, ignore_errors=True)" in generation


def test_deferred_cleanup_precedes_client_bound_updates_in_all_finalizers():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    sections = [
        source.split("    async def generate(", 1)[1].split(
            "    async def generate_slimsam", 1
        )[0],
        source.split("    async def generate_slimsam", 1)[1].split(
            "    async def on_upload", 1
        )[0],
        source.split("    async def on_upload", 1)[1].split(
            "    prompt_preview = None", 1
        )[0],
    ]
    for section in sections:
        finalizer = section.rsplit("finally:", 1)[1]
        assert finalizer.index('if state["cleanup_pending"]:') < finalizer.index(
            "output_frame.props" if "output_frame.props" in finalizer else "generate_button.enable"
        )


def test_svg_download_requires_a_candidate_and_successful_validation():
    from app.lifecycle import can_download_svg

    assert can_download_svg("<svg/>", True)
    assert not can_download_svg(None, True)
    assert not can_download_svg("", True)
    assert not can_download_svg("<svg/>", False)


def test_llm_and_slimsam_exports_are_gated_by_structural_validation():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    # LLM generation, SlimSAM conversion, and project restoration each validate the current SVG.
    assert source.count('state["svg_valid"] = report.valid') == 3
    assert source.count("can_download_svg(state[\"svg\"], state[\"svg_valid\"])") >= 4
    assert "Structural validation errors block SVG download." in source
    assert "SVG download is disabled." in source


def test_semantic_disconnect_skips_client_component_updates():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    semantic = source.split("    async def run_semantic()", 1)[1].split(
        "    async def on_upload", 1
    )[0]
    finalizer = semantic.rsplit("finally:", 1)[1]
    assert 'if state["cleanup_pending"]:' in finalizer
    assert finalizer.index("else:") < finalizer.index("generate_button.enable()")
    assert "semantic_button.enable()" in finalizer


def test_disconnect_exception_is_handled_by_each_async_operation():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    assert "class ClientDisconnected(Exception):" in source
    assert source.count("except ClientDisconnected:") >= 4
    assert "if state[\"cleanup_pending\"]:\n                raise ClientDisconnected" in source


def test_generation_and_slimsam_finalizers_skip_ui_updates_after_disconnect():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(
        encoding="utf-8"
    )
    for start, end in [
        ("    async def generate(", "    async def generate_slimsam"),
        ("    async def generate_slimsam", "    async def run_semantic"),
        ("    async def on_upload", "    prompt_preview = None"),
    ]:
        section = source.split(start, 1)[1].split(end, 1)[0]
        finalizer = section.rsplit("finally:", 1)[1]
        assert 'if state[\"cleanup_pending\"]:' in finalizer
        assert "else:" in finalizer
        assert finalizer.index("else:") < finalizer.index(
            "output_frame.props" if "output_frame.props" in finalizer else "generate_button.enable()"
        )
