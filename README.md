# AI-Assisted Tactile Graphic Generation

[![CI](https://img.shields.io/github/actions/workflow/status/mrhunsaker/AI_Assisted_Tactile_Graphics/ci.yml?branch=main&label=CI)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions/workflows/ci.yml)
[![Documentation build and deploy](https://img.shields.io/github/actions/workflow/status/mrhunsaker/AI_Assisted_Tactile_Graphics/docs.yml?branch=main&label=docs)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions/workflows/docs.yml)
[![Docs site](https://img.shields.io/badge/docs-GitHub%20Pages-4f8cff)](https://mrhunsaker.github.io/AI_Assisted_Tactile_Graphics/)
[![License: CC0 1.0](https://img.shields.io/badge/license-CC0%201.0-green)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![uv](https://img.shields.io/badge/package%20manager-uv-de5a76?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![Node.js 24+](https://img.shields.io/badge/Node.js-24%2B-339933?logo=nodedotjs&logoColor=white)](package.json)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898d4)](https://nicegui.io/)
[![OCR](https://img.shields.io/badge/OCR-RapidOCR%20%2B%20ONNX-0097a7)](docs/preprocessing.md)
[![Local semantic analysis](https://img.shields.io/badge/semantic%20analysis-local%20Florence--2-8f6cff)](docs/semantic-understanding.md)
[![Local segmentation](https://img.shields.io/badge/segmentation-local%20SlimSAM-8f6cff)](docs/slimsam.md)
[![Accessibility checks](https://img.shields.io/badge/accessibility-axe--core%20%2B%20keyboard-37a879)](docs/accessibility.md)
[![Contributions welcome](https://img.shields.io/badge/contributions-welcome-ff6b6b)](CONTRIBUTING.md)
[![Code of Conduct](https://img.shields.io/badge/code%20of%20conduct-Contributor%20Covenant-ffb547)](CODE_OF_CONDUCT.md)
[![Security policy](https://img.shields.io/badge/security-policy-blue)](SECURITY.md)
[![Privacy mode](https://img.shields.io/badge/privacy-local--only%20default-40a02b)](privacy.md)

A local-first NiceGUI studio for creating, inspecting, refining, and exporting Inkscape-editable SVG tactile-graphics drafts with AI assistance and explicit human review.

> **Privacy default:** `PRIVACY_MODE=local_only` is the default and blocks hosted LLM providers. Prompts, source images, OCR/analysis data, and SVG content are routed only to a loopback Ollama service when using the LLM route. Use a genuinely local Ollama model to keep student FERPA-protected information on the computer. Hosted OpenAI, Anthropic/Claude, Gemini, or OpenRouter processing requires the explicit `PRIVACY_MODE=provider` opt-in and must not be used for protected student information. See [privacy.md](privacy.md) for the full payload inventory and data-flow diagram.

> **Important:** This project is an authoring and review aid. A generated SVG, a successful structural validation report, and the companion worksheet do not certify BANA compliance, correct UEB transcription, tactile readability, or embosser suitability. Qualified review and physical test embossing remain necessary.

## What the application does

1. Accepts JPG/JPEG, PNG, BMP, and SVG source files up to 20 MB; the batch uploader additionally accepts multipage PDF, TIFF, and WebP documents.
2. Retains the original upload unchanged in a temporary, per-browser-page workspace.
3. Analyzes raster figures locally with Pillow, optional OpenCV geometry extraction, and PaddleOCR through RapidOCR/ONNX Runtime.
4. Presents OCR text and geometry candidates for human correction, inclusion, or exclusion.
5. Optionally runs Florence-2 locally for unverified region descriptions and approximate boxes. This is a separate user-triggered analysis action, not OCR or segmentation.
6. Offers two distinct output routes: configured LLM-based SVG generation/refinement, or explicit local SlimSAM raster segmentation and SVG assembly.
7. Applies the same SVG active-content safety gate and Python structural validator to outputs from both routes.
8. Provides a shared physical page/device profile, SVG preview, validation report, editable SVG download, UEB review worksheet, and a complete accessible HTML companion document with a long description and reading order.
9. Provides an ordered multipage/batch queue with page-level settings and generated results, and preserves that queue in versioned project archives.

## Processing pipeline

The application has two input branches and two output-generation routes. The batch uploader expands supported multipage documents into ordered pages; generation remains user-triggered per page. See [input format and batch workflow details](docs/input-formats.md). Local analysis is not equivalent to local generation: the default LLM route sends the source figure to the configured provider, while SlimSAM runs locally.

### End-to-end pipeline

```mermaid
flowchart TD
    A["Upload JPG / PNG / BMP / SVG or batch PDF / TIFF / WebP"] --> B["Validate extension, size and file content"]
    B --> C{"Source type"}
    C -->|"Raster"| D["Preserve original in session workspace"]
    D --> E["Pillow: EXIF, pixel guard, resize, RGB"]
    E --> F["Local image statistics and edge preview"]
    F --> G["Optional OpenCV: Canny, Hough lines, contours"]
    F --> H["Local PaddleOCR via RapidOCR / ONNX"]
    G --> I["Analysis report + OCR candidates"]
    H --> I
    I --> J["Human reviews OCR text and boxes"]
    J --> K{"Optional Florence-2 action"}
    K -->|"Run explicitly"| L["Local dense-region captions and approximate boxes"]
    K -->|"Skip"| M["Reviewed source and analysis context"]
    L --> M
    C -->|"SVG"| N["Parse XML and apply upload SVG safety gate"]
    N --> O["Keep SVG markup; skip raster CV and OCR"]
    O --> P{"Choose output route"}
    M --> P
    P -->|"LLM generation / refinement"| Q["Assemble instructions, guidance and analysis"]
    Q --> R["Prepare bounded JPEG derivative or include SVG markup"]
    R --> S["Configured LiteLLM provider"]
    S --> T["Extract SVG from streamed response"]
    P -->|"Raster only: SlimSAM"| U["Local point-prompted segmentation"]
    U --> V["Filter masks and assemble editable SVG"]
    T --> W["Shared output checks"]
    V --> W
    W --> X["SVG active-content safety gate"]
    X --> Y["Python structural tactile-SVG validator"]
    Y --> Z["Preview, report and export controls"]
    Z --> AA["Human Inkscape / transcription / tactile review"]
    AA --> AB["Physical test emboss and evaluation"]
    Z -->|"Refine (LLM route)"| Q
```

### Raster preprocessing and OCR

- The source image is preserved; analysis works on a derivative.
- Images above 40 million source pixels are rejected for local analysis.
- The analysis image is EXIF-corrected, RGB-normalized, and limited to a 1,400-pixel longest side.
- Pillow computes baseline image statistics and edges. If installed, OpenCV adds Canny edges, Hough line segments, and external contours.
- RapidOCR runs the configured PaddleOCR detector/recognizer pair locally through ONNX Runtime.
- OCR candidates include text, confidence scores, and approximate boxes in normalized analysis-image coordinates. Reviewers can edit text and geometry or exclude candidates.
- OCR confidence is not a correctness probability. OCR and CV findings are advisory, not semantic interpretation.

### Optional Florence-2 semantic analysis

Florence-2 Base FT is an explicit, local action on raster input. It adds up to 100 unverified dense-region descriptions and approximate boxes, plus geometric OCR-overlap hints. It does not create labels, Braille, keys, or SVG geometry, and does not confirm label-to-component relationships. Its report can be supplied as advisory context to the later LLM route. The model is lazy-loaded from a pinned Hugging Face revision; the custom Transformers implementation is loaded with `trust_remote_code=True`, which is a code-execution trust boundary. See [Semantic diagram understanding](docs/semantic-understanding.md).

### Output route A: configured LLM

The default route uses LiteLLM with the configured Ollama, OpenAI, Anthropic, Gemini, or OpenRouter provider. For raster input, the provider receives a bounded JPEG derivative of the original and may also receive the local edge-analysis preview. For SVG input, it receives the SVG markup as text. The prompt includes user instructions, machine-readable tactile guidance, local analysis JSON, and accepted non-empty OCR labels. Refinement also includes the previous SVG while retaining the original upload as the source of truth.

**Provider privacy applies.** If a hosted provider is configured, source images and the edge preview leave the local host and are processed under that provider's terms. Ollama can be local depending on its deployment. Do not treat the whole application as 100% local.

### Output route B: local SlimSAM

SlimSAM is a separate, explicit route for raster figures only. It does not call LiteLLM or run automatically during upload or default generation. When the user selects **Run SlimSAM Conversion**, the pinned SlimSAM checkpoint and processor are loaded lazily and cached. The implementation derives point prompts from detected leader-tip candidates and foreground points around in-figure labels, computes image embeddings, evaluates and filters masks, then assembles editable SVG paths, leader lines, print labels, and (when supplied) vector Braille dots from reviewed UEB Unicode translations.

SlimSAM masks are not semantic object identities. Prompt heuristics and OCR geometry can be wrong, and output may omit, merge, or misidentify regions. Braille dots are emitted only from explicitly translated, accepted labels using Liblouis UEB Grade 1 or Grade 2 tables; labels without a saved translation receive no Braille dots. Every translation remains a draft for qualified proofreading, not BANA certification. Install the optional translator with `uv pip install -r requirements-ueb.txt` after `uv sync`. See [UEB translation and SlimSAM conversion](docs/slimsam.md).

### Shared output safety and validation

Both output routes pass through the same checks:

1. The SVG safety gate rejects selected active elements, event handlers, executable URL patterns, and external resource references. It is a conservative gate, not a complete sanitizer.
2. The Python structural validator checks a defined subset of XML, Inkscape layer, braille-character, geometry, spacing, component-variety, and page-bound rules.
3. Structural errors disable SVG download; warnings alone do not. The candidate can remain available for inspection or refinement.
4. A clean report is not proof of semantic correctness, braille accuracy, physical clearance, tactile readability, or standards compliance.

Projects can be saved as versioned `.tactileproj` archives containing the original source, normalized analysis assets, output settings, reviewed labels and prompts, editable masks, SVG and geometry history, companion-document content, and provenance. Project archives include SHA-256 integrity metadata, schema versioning, strict member/path limits, and revision snapshots with rollback. Imported projects are validated and their SVG is rechecked before downloads are enabled.

See the [quality evaluation guide](docs/evaluation.md) for synthetic fixtures and OCR, segmentation, Braille, SVG, and tactile-review metrics.

The Markdown UEB worksheet preserves reviewed source labels and draft translations for a qualified transcriber. The separate HTML companion document includes an overview, long description, explicit reading order, key/legend entries, tactile conventions, reviewed labels, and the Braille sequences present in the SVG. Its completeness and saved-translation parity are checked before export. Neither document certifies BANA compliance or replaces qualified review and physical proofing.

## Quick start

Requirements: Python 3.12.x, [uv](https://docs.astral.sh/uv/), a configured LLM provider, and (for the full local OCR/CV workflow) the optional vision dependencies.

```bash
git clone https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics.git
cd AI_Assisted_Tactile_Graphics

# AMD ROCm 6.3 on compatible Linux hardware:
uv sync --extra vision --extra rocm

# Or CPU-only:
# uv sync --extra vision --extra cpu

cp .env.template .env
$EDITOR .env
uv run tactile-diagram-generator
```

The application starts at http://127.0.0.1:7572 unless `HOST` or `PORT` is changed. Use the installed console entry point; invoking `uv run app/main.py` directly bypasses startup compatibility setup.

The `rocm` and `cpu` extras are mutually exclusive. The ROCm extra selects ROCm 6.3 PyTorch wheels and ROCm Triton on Linux. PyTorch exposes ROCm through its historical `torch.cuda` API, but the application checks `torch.version.hip` and never selects an NVIDIA CUDA build. A compatible AMD GPU and host driver/runtime are required for acceleration; otherwise use CPU.

### Optional local model routes

```bash
# Florence-2 local semantic analysis
uv sync --extra vision --extra rocm --extra semantic

# SlimSAM local segmentation (add --extra semantic if you also need Florence-2)
uv sync --extra vision --extra rocm --extra slimsam

# CPU-only alternative: replace --extra rocm with --extra cpu
```

Model weights are downloaded from Hugging Face on first explicit use and cached locally. Florence-2 is pinned to `f6c1a25888ffc1d945ee8a1a77ac833c7303d46e`; SlimSAM is pinned to `79c09c1ce6b4ae51f00634ed171d9b8e888f6911`. The Florence-2 repository's custom Transformers code is loaded with `trust_remote_code=True`; review that code and accept the trust boundary before enabling the feature.

## Optional model validation

Ordinary CI uses mocks for model integration and does not download the real checkpoints. To run real CPU inference smoke tests:

```bash
uv sync --extra dev --extra cpu --extra slimsam --extra semantic
TACTILE_RUN_MODEL_SMOKE=1 uv run pytest -q -s tests/test_model_smoke.py
```

For AMD ROCm hardware, use `--extra rocm` instead of `--extra cpu` on a compatible Linux host with ROCm 6.3. The CI workflow's `run_rocm_model_smoke` input requires a self-hosted runner labelled `amd-rocm`. A skipped job is not evidence of successful hardware inference. Smoke tests establish that inference executes, not model quality or tactile correctness.

## Documentation

The complete guides are available on the [GitHub Pages documentation site](https://mrhunsaker.github.io/AI_Assisted_Tactile_Graphics/).

| Guide | Contents |
|---|---|
| [System architecture](docs/architecture.md) | Components, trust boundaries, data flow, session state, sequence diagrams |
| [End-to-end workflow](docs/workflow.md) | Upload decisions, preprocessing, OCR review, output routes, export and failure handling |
| [Installation and operations](docs/installation.md) | Setup, optional dependencies, AMD ROCm/CPU, environment and troubleshooting |
| [User guide](docs/user-guide.md) | Studio operation, review controls, generation and export |
| [Providers](docs/providers.md) | Ollama, OpenAI, Anthropic, Gemini, OpenRouter and vision requirements |
| [Preprocessing and OCR](docs/preprocessing.md) | Pillow, OpenCV, PaddleOCR model pairing, coordinates and benchmark |
| [Semantic diagram understanding](docs/semantic-understanding.md) | Florence-2, trust boundary, review and evaluation |
| [SlimSAM conversion](docs/slimsam.md) | Local segmentation, point prompts, output limitations and model setup |
| [Interface accessibility](docs/accessibility.md) | Keyboard, screen-reader, upload and automated accessibility checks |
| [SVG safety and validation](docs/validation.md) | Safety gate, Python/Node validators, rule coverage and limitations |
| [Development](docs/development.md) | Repository layout, tests, CI, documentation builds and contribution workflow |

Preview locally with `uv sync --extra docs`, then `uv run mkdocs serve` or `uv run zensical serve`.

## Important limits and safety notes

- Hosted LLM providers receive raster source images and the local edge-analysis preview; SVG source is sent as text. Review provider privacy and retention terms.
- The application has no built-in authentication, multi-user persistent project store, or durable audit storage. Keep it bound to localhost unless you add access controls and TLS.
- OCR confidence, OpenCV geometry, Florence-2 descriptions, OCR overlap hints, and SlimSAM masks are model or geometry suggestions, not verified facts.
- OCR boxes refer to the normalized analysis image, not necessarily the original pixel grid.
- The SVG safety gate is not a complete sanitizer; structural validation checks only an implemented subset of SVG/tactile requirements.
- UEB translation is explicit and opt-in. The LLM receives saved UEB Unicode cells as structured review data; SlimSAM emits vector dots only from those saved cells. Neither route certifies transcription. A qualified transcriber must verify grade, indicators, context, technical notation, Braille ASCII, and final tactile layout.
- The OCR benchmark measures case-insensitive word-set overlap, not ordering, duplicate occurrences, or bounding-box localization. No broad accuracy claim is made without representative labelled data.
- No automated result certifies BANA compliance, tactile readability, or embosser suitability. Review in Inkscape, verify transcription and geometry, physically test-emboss, and evaluate with tactile readers.

## Standalone validators and guidance

- Machine-readable generation guidance: [prompts/generate-tactile-graphics-standards.json](prompts/generate-tactile-graphics-standards.json)
- Python validator: [validate_tactile_svg.py](validate_tactile_svg.py)
- Node.js validator: [validate-tactile-svg.ts](validate-tactile-svg.ts)
- Local OCR benchmark: [app/ocr_benchmark.py](app/ocr_benchmark.py)

```bash
python validate_tactile_svg.py graphic.svg --standards prompts/generate-tactile-graphics-standards.json --json
npm install
node validate-tactile-svg.ts graphic.svg --json
```

See [SVG safety and validation](docs/validation.md) for the distinction between the application's safety gate and its structural validators.

## Contributing and project policies

Contributions are welcome from tactile-graphics specialists, braille readers, accessibility practitioners, educators, and developers. See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [LICENSE](LICENSE).

Do not submit confidential source figures, personal information, API keys, or provider credentials in issues, fixtures, or pull requests.
