# Semantic diagram understanding

## Purpose and scope

The optional semantic-analysis action uses Florence-2 Base FT to describe visible regions in a raster diagram and estimate their bounding boxes. It is a local, human-review aid layered on top of the existing Pillow/OpenCV/PaddleOCR analysis. It does not replace the configured LLM used for SVG generation, and it does not replace OCR, segmentation, or tactile-graphics review.

The feature is deliberately separate from upload preprocessing and from the default generation path. A user must explicitly select **Run local semantic region analysis** after a raster image has been uploaded.

## Runtime and model

- Model: `microsoft/Florence-2-base-ft`.
- Immutable Hugging Face revision: `f6c1a25888ffc1d945ee8a1a77ac833c7303d46e` (pinned in `app/semantic.py`).
- Task: `<DENSE_REGION_CAPTION>`.
- Runtime: Hugging Face Transformers and PyTorch.
- Model and processor are imported and loaded lazily on the first explicit run, then cached for the process.
- Inference executes on the local application host. The image is not sent to the configured LiteLLM provider by this semantic step.
- The first run may download model weights and model implementation files from Hugging Face. The model repository's custom Transformers implementation is loaded with `trust_remote_code=True`. The immutable revision pin prevents the default branch from silently moving, but it does not make the custom code intrinsically safe; review that code and accept the code-execution trust boundary before enabling the feature.
- Inference uses AMD ROCm when the ROCm extra and a compatible AMD runtime are available; otherwise it uses CPU. The model currently uses float32 inference. Memory use and latency depend on the host and image size.

Install the optional dependency group:

```bash
uv sync --extra vision --extra rocm --extra semantic
```

For CPU-only inference, replace `--extra rocm` with `--extra cpu`. Use uv for these model extras so the explicit CPU/ROCm PyTorch wheel source is honored; pip does not read `tool.uv.sources`.

## Data flow

```mermaid
flowchart TD
    A["Raster upload"] --> B["Pillow normalization (max side 1400 px)"]
    B --> C["OpenCV geometry (optional)"]
    B --> D["PaddleOCR via RapidOCR"]
    C --> E["Local analysis report"]
    D --> E
    E --> F["Human OCR review"]
    F --> G{"User runs semantic analysis?"}
    B --> G
    G -->|No| H["Continue with existing report"]
    G -->|Yes| I["Florence-2 dense-region captioning"]
    I --> J["Descriptions and approximate pixel boxes"]
    F --> K["OCR text and pixel boxes"]
    K --> L["Tentative geometric overlap hints"]
    J --> L
    L --> M["Unverified semantic review report"]
    H --> N["LLM SVG workflow or SlimSAM route"]
    M --> N
    N --> O["Human review, SVG safety and validation"]
```

Florence-2 is run against the normalized local image. Its output is bounded to at most 100 region records. Each record includes a short description, an approximate pixel bounding box, an explicit `unverified` review status, and zero or more OCR overlap hints.

The overlap hints are computed geometrically from the region and OCR boxes. They do not establish that an OCR label names the described region. They are included as prompts for human inspection only.

## Trust and output boundaries

- OCR remains the source of candidate printed text. Florence-2 captions are not treated as exact transcription.
- Semantic descriptions and boxes are not verified object identities or authoritative scientific interpretations.
- Florence-2 dense-region boxes are not segmentation masks and are not used as SlimSAM prompts.
- Semantic output does not automatically create SVG labels, Braille, keys, or tactile geometry.
- The semantic report is included in the analysis JSON that can be supplied to the existing LLM generation prompt as advisory context.
- The original upload remains unchanged and is still the visual source of truth.
- A missing dependency, model download failure, or inference error is reported without disabling the existing OCR, LLM, or SlimSAM routes.

The model can hallucinate, omit regions, merge adjacent objects, misplace boxes, or describe visual appearance rather than scientific function. Verify every suggestion against the original figure and authoritative instructional context. Do not use it as a substitute for a qualified transcriber or tactile-graphics reviewer.

## Testing and evaluation

Unit tests cover box normalization, clipping, invalid records, and the non-authoritative OCR overlap hints without downloading model weights. CI does not run the full model. Before relying on the feature, evaluate it on representative diagrams including unlabeled components, overlapping labels, leader lines, small components, and diagrams with dense text. Record region recall, box localization quality, hallucination rate, runtime, and peak memory. A successful inference is not evidence of semantic correctness or tactile quality.
