# SlimSAM conversion

## Purpose and scope

The SlimSAM route is an explicit, local segmentation workflow for raster figures. It is separate from both upload preprocessing and the default LLM-based SVG generation path. It does not call the configured LiteLLM provider. The model is loaded only after the user selects **Run SlimSAM Conversion**; model weights and processor files are then cached for reuse by the application process.

SlimSAM is a segmentation aid, not a semantic diagram-understanding system. A mask does not establish what an object represents, whether a region is important, or how it should be rendered tactually. Review all resulting geometry against the original source.

## Runtime and model

- Hugging Face model: `Zigeng/SlimSAM-uniform-77`.
- Immutable model revision: `79c09c1ce6b4ae51f00634ed171d9b8e888f6911` (pinned in `app/slimsam.py`).
- Runtime: Transformers SAM implementation and PyTorch.
- Device selection: AMD ROCm when a HIP-enabled PyTorch runtime and compatible GPU are available; otherwise CPU. NVIDIA CUDA is not selected.
- Loading and inference are lazy and process-cached. The first conversion may download model files from Hugging Face and may require substantial memory and time.

Install the route with one of the supported backends:

~~~bash
# AMD ROCm 6.3 on compatible Linux hardware
uv sync --extra vision --extra rocm --extra slimsam

# CPU-only
uv sync --extra vision --extra cpu --extra slimsam
~~~

The `rocm` and `cpu` extras are mutually exclusive. Use uv rather than pip for these backend extras so the explicit PyTorch wheel indexes in `pyproject.toml` are honored. See [Installation and operations](installation.md) for runtime verification.

## Processing approach

The conversion path uses the normalized local raster image and the reviewed OCR candidates as geometric context. It derives point prompts from detected leader-tip candidates and foreground points around in-figure labels, computes the image embedding once, evaluates prompted masks, filters candidates, and assembles editable SVG elements. The output can include independently editable part paths, leader lines, print labels, and (when supplied) vector Braille dots from reviewed UEB Unicode translations.

The implementation is designed around point prompts and figure geometry rather than a one-click semantic segmentation claim. OCR boxes and leader-line heuristics are imperfect; incorrect prompts can produce missing, merged, or unrelated masks. The reviewer must inspect the segmentation and the generated SVG rather than accepting it as a finished tactile diagram.

## Manual prompt editing

The studio also provides a **Manual SlimSAM prompts** panel after local raster preprocessing. Prompts are entered in normalized source-image pixel coordinates and grouped by region name. Positive points identify foreground, negative points identify background, and one bounding box may be supplied for each region. A region may be created entirely from manual prompts even when OCR returns no labels. Manual prompts with the same name as a reviewed OCR label are combined with that label's automatic prompts. Coordinates are checked against the normalized image bounds before inference; invalid boxes and negative-only regions are rejected.

These controls are the prompt-authoring stage. After a successful conversion, the **Mask preview and refinement** panel exposes the actual source-pixel masks and a color-overlay preview.

## Mask preview and refinement

The refinement panel operates on the generated binary masks without rerunning model inference:

- **Paint/erase:** apply an interpolated circular brush stroke using start/end X/Y coordinates and a radius, all in normalized source-image pixels.
- **Split:** separate one mask into its 8-connected components, ordered largest first. This is a geometric split; it does not infer a semantic boundary through a connected component.
- **Merge:** union two or more mask slots by their displayed one-based indices.
- **Undo/reset:** retain up to 30 in-session edit snapshots and restore the original SlimSAM masks.
- **Preview/export:** show a tinted overlay on the normalized source and rebuild the editable SVG from the current masks. Every edit passes through SVG safety and structural validation before download is enabled.

The source image and initial masks remain unchanged. Edits are session-local and are discarded on a new upload or browser-session cleanup. The coordinate-based controls are keyboard-accessible; they are not yet a pointer-driven canvas editor.

## UEB translation and Braille output

Braille dots are emitted only when a reviewer explicitly translates accepted source labels in the local analysis panel. The reviewer selects UEB Grade 1 (uncontracted) or Grade 2 (contracted); the application uses the corresponding Liblouis tables and retains both Unicode Braille and six-dot Braille ASCII. Install the optional translator after the normal project sync:

~~~bash
uv pip install -r requirements-ueb.txt
~~~

The SlimSAM renderer converts the saved Unicode Braille cells directly into editable vector dots. It does not perform a second character mapping. Labels without an explicit UEB translation are not assigned Braille dots. Changing source label text or the selected grade invalidates its prior translation. A qualified transcriber must still verify every translation, indicators, technical notation, context, and association with the print label. The output is a draft, not BANA certification or production approval.

## Output, safety, and review

SlimSAM and LLM generation share the output page/device profile and physical calibration controls. The generated SVG is passed through the same SVG active-content safety gate and Python structural validator. Structural errors disable SVG download, but a clean report is not proof of mask accuracy, tactile legibility, or standards compliance.

Before production:

1. Compare each mask and part path with the original figure.
2. Confirm leader lines terminate at the intended components and do not cross ambiguously.
3. Verify print labels and their spatial associations.
4. Have all braille checked by a qualified transcriber.
5. Inspect editable layers and physical page geometry in Inkscape.
6. Calibrate on the actual paper and embosser, then test-emboss and evaluate with tactile readers.

## Testing

Ordinary CI tests model integration with mocks and does not download the checkpoint. Real model execution is opt-in:

~~~bash
uv sync --extra dev --extra cpu --extra slimsam --extra semantic
TACTILE_RUN_MODEL_SMOKE=1 uv run pytest -q -s tests/test_model_smoke.py
~~~

For AMD hardware, replace `--extra cpu` with `--extra rocm` on a compatible Linux host with ROCm 6.3. The manual CI input `run_rocm_model_smoke` uses a self-hosted runner labelled `amd-rocm`. A skipped hardware job does not validate GPU inference.
