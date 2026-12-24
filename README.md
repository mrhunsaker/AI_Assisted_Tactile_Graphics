# AI-Assisted Tactile Graphic Generation

[![CI](https://img.shields.io/github/actions/workflow/status/mrhunsaker/AI_Assisted_Tactile_Graphics/ci.yml?label=CI)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org/)
[![Node](https://img.shields.io/badge/Node.js-24%2B-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/)
[![License](https://img.shields.io/github/license/mrhunsaker/AI_Assisted_Tactile_Graphics)](LICENSE)

A local-first NiceGUI studio for creating, inspecting, refining, and exporting Inkscape-editable SVG tactile graphics with AI assistance and explicit human review.

> **Important:** This project is an authoring and review aid. A generated SVG, a successful structural validation report, and the companion worksheet do not certify BANA compliance, correct UEB transcription, tactile readability, or embosser suitability. Qualified review and physical test embossing remain necessary.

## What the application does

1. Accepts raster figures (JPG/JPEG, PNG, BMP) and SVG source files, up to 20 MB.
2. Preserves the uploaded source unchanged for the active browser session.
3. Analyzes raster images locally using Pillow, optional OpenCV geometry extraction, and PaddleOCR through RapidOCR/ONNX Runtime.
4. Presents OCR text and geometry candidates for correction and inclusion/exclusion by the user.
5. Uses the configured vision-capable LLM provider for the default SVG-generation and refinement workflow.
6. Offers a separate, explicit **Run local semantic region analysis** action using Florence-2 for unverified region descriptions and approximate boxes. It is independent of OCR and does not create tactile labels.
7. Offers a separate, explicit **Run SlimSAM Conversion** action. It is never part of upload preprocessing or the default LLM run; Torch, Transformers, and the SlimSAM checkpoint are loaded only after the user presses that button.
8. Builds point prompts from detected leader tips or foreground points around in-figure labels, computes one image embedding, filters candidate masks, and exports independently editable part paths, leader lines, print labels, and preliminary uncontracted braille dots.
9. Applies an SVG active-content safety gate and runs a separate structural tactile-SVG validator.
10. Supports a global physical output profile shared by both generation routes: US Letter swell paper by default, optional 11.5 × 11 inch embosser stock, and device guidance for ViewPlus Delta or Index Basic-D V5.
11. Exports the generated SVG and a companion transcription-review worksheet.

## Quick start

Requirements: Python 3.12.x, [uv](https://docs.astral.sh/uv/), a configured LLM provider, and (for the full local OCR/CV workflow) the optional vision dependencies.

~~~bash
git clone https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics.git
cd AI_Assisted_Tactile_Graphics

# Synchronize the environment, including local OCR and CV support.
uv sync --extra vision --extra rocm

# Configure provider/model credentials and options.
cp .env.template .env
$EDITOR .env

# Start the application.
uv run tactile-diagram-generator
~~~

The console command is declared in the project metadata. The first uv run synchronizes the project environment and invokes the installed entry point. The NiceGUI server starts at http://127.0.0.1:7572 unless HOST/PORT are changed in .env.

The optional model runtimes use **AMD ROCm 6.3 on Linux**. The `rocm` extra selects ROCm-enabled PyTorch and ROCm Triton wheels; it is mutually exclusive with the `cpu` extra. PyTorch exposes ROCm through its legacy `torch.cuda` API, but this application checks `torch.version.hip` and will never select an NVIDIA CUDA build. On a machine without supported AMD ROCm hardware, use `uv sync --extra vision --extra cpu` for CPU inference.

To enable optional local semantic analysis, install its separate inference dependencies:

~~~bash
uv sync --extra vision --extra rocm --extra semantic
~~~

The first semantic run downloads the Florence-2 Base FT model and its Transformers implementation from Hugging Face at a pinned repository revision. Model code is loaded with Transformers' trust_remote_code option, so this feature should only be enabled when that code-execution trust boundary is acceptable. Inference runs on the local host; the semantic stage does not send the source image to the configured LLM provider. See [Semantic diagram understanding](docs/semantic-understanding.md).

To enable the optional SlimSAM route, install its separate inference dependencies as well:

~~~bash
uv sync --extra vision --extra rocm --extra semantic --extra slimsam
~~~

The model checkpoint is fetched from Hugging Face at a pinned repository revision and cached locally on the first **Run SlimSAM Conversion** button press, not during installation, startup, upload, or the default LLM workflow. The conversion runs locally after the checkpoint is available. The SVG's braille is a preliminary uncontracted English character mapping (letters, digits, and limited punctuation), not a complete UEB translator; verify and correct it with a qualified braille transcriber before production.

## Output page and embosser profiles

The **Output page and device** settings apply to both the LLM and SlimSAM routes:

- **US Letter / swell paper (8.5 × 11 in)** is the default.
- **11.5 × 11 in** is available for embosser stock (292.1 × 279.4 mm).
- **Swell-form / microcapsule paper** is the default device profile.
- **ViewPlus Delta** guidance records the published 100 DPI tactile placement resolution and 1/17 inch minimum graphic-dot spacing. The UI also lets you select one of the five published Braille spacing standards (American Library of Congress, American National Library of the Blind, Marburg Medium, Japanese Micro Braille, or Korean Standard).
- **Index Basic-D V5** guidance records the published 500 DPI coordinate positioning resolution and offers its 2.2, 2.5, and 3.2 mm braille font-size selections. This coordinate resolution is not the physical dot diameter or a guarantee that dots can be embossed safely at 0.05 mm spacing.

The 11.5 × 11 inch page is within the published paper-width limits of both devices: the ViewPlus Delta supports up to 12 inches and its manual lists an 11.5 × 11 inch form; the Index Basic-D V5 supports paper widths up to 12.8 inches and lengths up to 17 inches. See the [ViewPlus Delta specifications](https://viewplus.com/product/vp-delta-2/), [ViewPlus Delta form-size reference](https://viewplus.com/wp-content/uploads/2018/05/VPDelta_UM_EN_20180510.pdf), and [Index Basic-D V5 specifications](https://indexbraille.com/product/basic-d-v5/).

These profiles guide SVG page geometry and generation instructions; they do not install printer drivers or control embosser firmware. Braille spacing, paper feed/form settings, dot height, line spacing, and minimum clearances must still be set in the manufacturer's software and verified with a physical proof on the actual stock. In particular, nominal positioning DPI must not be mistaken for physical dot density.

The entry point applies a narrow compatibility shim before importing NiceGUI because the vbuild dependency still references pkgutil.find_loader, removed in Python 3.14. Running uv run app/main.py bypasses this entry point and is not the supported launch command.

For a minimal install without local OCR/CV extras, use uv sync instead of uv sync --extra vision. The app can still run, but OCR/OpenCV analysis will report unavailable. See [Installation](docs/installation.md) and [Provider configuration](docs/providers.md).

## Maintainer remediation runbook

The following steps are required to complete the currently proposed runtime and dependency-reproducibility remediations. They are maintainer actions; the pull requests are intentionally not merged automatically.

### Verify real SlimSAM and Florence-2 inference

After [the optional model-runtime test PR](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/pull/14) is merged:

1. Open **Actions → CI** in the GitHub repository.
2. Select **Run workflow** on the `main` branch.
3. Enable **run_model_smoke** and start the workflow. Leave it disabled for ordinary CI runs.
4. Confirm the **Optional SlimSAM and Florence-2 runtime smoke tests** job completes successfully. The job downloads model checkpoints and can take substantially longer than the regular test suite.
5. If it fails, inspect the failed step's log before changing model code or dependency constraints. A successful CPU smoke test confirms that inference executes; it does not establish segmentation quality, semantic accuracy, or tactile correctness.

For actual AMD hardware validation, register a Linux x64 self-hosted GitHub Actions runner with the custom label `amd-rocm`, a compatible AMD GPU, and the ROCm 6.3 host runtime/driver. Then run **Actions → CI** on `main`, enable **run_rocm_model_smoke**, and confirm the **AMD ROCm SlimSAM and Florence-2 hardware smoke tests** job completes. This job asserts `torch.version.hip` is present and `torch.cuda.is_available()` is true before downloading checkpoints and running inference. It remains opt-in and will not run on GitHub-hosted CPU runners.

To run the same test locally after installing the optional dependencies:

~~~bash
uv sync --extra vision --extra rocm --extra semantic --extra slimsam
TACTILE_RUN_MODEL_SMOKE=1 uv run pytest -q -s tests/test_model_smoke.py
~~~

### Generate and adopt dependency lockfiles

After [the lockfile-generation workflow PR](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/pull/16) is merged:

1. Open **Actions → Refresh dependency lockfiles**.
2. Select **Run workflow** on the `main` branch.
3. Wait for the workflow to open its generated lockfile pull request.
4. Review `uv.lock` and `package-lock.json`, including transitive version changes and Python platform markers, then run the pull request's CI checks.
5. Merge the generated lockfile PR only after that review and validation.

Once both lockfiles are present on `main`, update CI in a separate reviewed change:
- Replace Python's `pip install -e ".[dev]"` with `uv sync --locked --extra dev`; use `uv sync --locked` in the accessibility job where no development extra is required.
- Replace each `npm install` with `npm ci`.
- Keep optional model dependencies out of ordinary CI unless the job is specifically intended to exercise those model runtimes.

Do not switch CI to locked installation before both lockfiles have been generated and merged. If dependency manifests change later, rerun **Refresh dependency lockfiles**, review its proposed update, and merge the lockfile refresh before relying on locked CI.

## Architecture at a glance

~~~mermaid
flowchart TD
    U[User uploads figure] --> T{File type?}
    T -->|Raster| P[Pillow normalization]
    P --> C[Optional OpenCV analysis]
    C --> O[PaddleOCR via RapidOCR]
    O --> R[Human OCR review]
    R --> Q{Explicitly run semantic analysis?}
    Q -->|Yes| F[Local Florence-2 region captions and approximate boxes]
    F --> H[Unverified suggestions and geometric OCR overlap hints]
    Q -->|No| G[Prompt and image assembly]
    H --> G
    T -->|SVG| S[SVG XML and active-content checks]
    S --> G
    G --> L[Configured LLM provider]
    L --> X[Generated SVG]
    X --> A[SVG safety gate]
    A --> V[Structural tactile-SVG validation]
    V --> D[Preview, report, SVG and worksheet]
    D --> I{Refine?}
    I -->|Yes| G
    I -->|No| J[Human review and test emboss]
~~~

The diagram is an overview, not a claim that the local analysis is authoritative. The original figure remains the visual source of truth.

## Documentation

| Guide | Contents |
|---|---|
| [System architecture](docs/architecture.md) | Components, trust boundaries, data flow, state, sequence diagram |
| [End-to-end workflow](docs/workflow.md) | Upload decisions, raster/SVG paths, OCR review, generation and refinement |
| [Installation and operations](docs/installation.md) | Setup, optional dependencies, environment, runtime and troubleshooting |
| [User guide](docs/user-guide.md) | Step-by-step use of the studio and review controls |
| [Providers](docs/providers.md) | Ollama, OpenAI, Anthropic, Gemini, OpenRouter and vision requirements |
| [Preprocessing and OCR](docs/preprocessing.md) | Pillow, OpenCV, PaddleOCR model pairing, coordinates and benchmark |
| [Semantic diagram understanding](docs/semantic-understanding.md) | Optional local Florence-2 region descriptions, trust boundary, review and evaluation |
| [SVG safety and validation](docs/validation.md) | Safety gate, Python/Node validators, rule coverage and limitations |
| [Development](docs/development.md) | Repository layout, tests, CI, documentation builds and contribution workflow |

The documentation site is configured for both MkDocs and Zensical. Install docs dependencies with the docs extra, then run mkdocs serve or zensical serve.

## Important limits and safety notes

- PaddleOCR confidence is not a correctness probability. Verify every label and its location against the original.
- OCR coordinates refer to the normalized analysis image, not necessarily the original upload's pixel grid.
- OpenCV results are geometric hints, not semantic object recognition. Optional Florence-2 descriptions are unverified semantic suggestions; approximate boxes and OCR overlap hints do not establish object identity or label relationships.
- Raster image generation requires a vision-capable provider model. Set LLM_SUPPORTS_VISION=false to fail explicitly when the selected model is text-only.
- Hosted providers receive the original raster image and the local edge-analysis preview. Review the provider's data-retention and privacy terms before uploading sensitive material. SVG input is sent as SVG text.
- The SVG safety gate rejects selected active elements, event handlers, executable URLs, and external resource references. It is not a complete sanitizer.
- Structural validation is approximate and does not establish tactile legibility or standards compliance.
- The companion worksheet is a draft. The default LLM workflow does not generate braille. The optional SlimSAM route emits preliminary uncontracted English braille dots from a limited character map; it does not implement the complete UEB rules or guarantee correct transcription, placement, or tactile readability.
- The OCR benchmark measures case-insensitive word-set overlap; it does not measure text order, duplicate occurrences, or bounding-box localization. No real-world accuracy claim is made without a representative labelled corpus.
- The application has no built-in authentication or multi-user persistent project store. Keep the service bound to localhost unless you add appropriate access controls and TLS.

## Standalone validators and guidance

- Machine-readable generation guidance: [prompts/generate-tactile-graphics-standards.json](prompts/generate-tactile-graphics-standards.json)
- Python validator: [validate_tactile_svg.py](validate_tactile_svg.py)
- Node.js validator: [validate-tactile-svg.ts](validate-tactile-svg.ts)
- Local OCR benchmark: [app/ocr_benchmark.py](app/ocr_benchmark.py)

Python validation example:

~~~bash
python validate_tactile_svg.py graphic.svg --standards prompts/generate-tactile-graphics-standards.json --json
~~~

Node validation example:

~~~bash
npm install
node validate-tactile-svg.ts graphic.svg --json
~~~

See [SVG safety and validation](docs/validation.md) for the distinction between the app's safety gate and the two structural validators.

## Contributing and project policies

Contributions are welcome from tactile-graphics specialists, braille readers, accessibility practitioners, educators, and developers. See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [LICENSE](LICENSE).

Do not submit confidential source figures, personal information, API keys, or provider credentials in issues, fixtures, or pull requests.
