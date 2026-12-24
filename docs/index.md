# AI-Assisted Tactile Graphics

A local-first, human-reviewed NiceGUI workflow for turning source figures into editable SVG tactile-graphics drafts.

## Start here

- New installation: [Installation and operations](installation.md)
- First-time use: [User guide](user-guide.md)
- Understand the system: [Architecture](architecture.md) and [end-to-end workflow](workflow.md)
- OCR and image analysis: [Preprocessing and OCR](preprocessing.md)
- Optional semantic analysis: [Semantic diagram understanding](semantic-understanding.md)
- Local segmentation: [SlimSAM conversion](slimsam.md)
- Output review: [SVG safety and validation](validation.md)
- Provider setup: [Provider configuration](providers.md)
- Interface accessibility: [Accessibility guide](accessibility.md)
- Code changes: [Development guide](development.md)

## End-to-end overview

~~~mermaid
flowchart TD
    A[Upload] --> B{Raster or SVG?}
    B -->|Raster| C[Local normalization, CV and OCR]
    B -->|SVG| D[Parse and safety-check vector source]
    C --> E[Human review of OCR]
    E --> F{Run optional semantic analysis?}
    F -->|Yes| G[Local Florence-2 region descriptions and approximate boxes]
    G --> H[Unverified review hints]
    H --> ROUTE{Choose output route}
    F -->|No| ROUTE
    D --> ROUTE
    ROUTE -->|LLM| I[Assemble source and prompt]
    I --> J[LLM generates SVG]
    ROUTE -->|Raster only: SlimSAM| S[Local point-prompted segmentation]
    S --> K[Safety gate]
    J --> K
    K --> L[Structural report]
    L --> M[Human review and export]
    M --> N[Optional refinement]
    N --> I
~~~

## Standards and accessibility disclaimer

Prompt guidance and machine checks are aids, not certification. They do not certify BANA compliance, UEB transcription, tactile legibility, accessibility, or embosser suitability. A qualified transcriber and tactile-graphics reviewer must inspect the output, and the final physical production must be test-embossed and evaluated with tactile readers.

## Scope

The application supports JPG/JPEG, PNG, BMP, and SVG uploads. Raster preprocessing and OCR are local; SVG generation is performed by the configured LLM provider. The default OCR engine uses the TactiDiagram PaddleOCR model pairing through RapidOCR and ONNX Runtime. An explicit optional Florence-2 action can add unverified region descriptions and approximate boxes for review. A separate explicit SlimSAM action performs local point-prompted segmentation on raster input and creates editable SVG geometry; it is not the default LLM workflow. Both output routes pass through the same SVG safety gate and structural validator. See the detailed guides for model, data-flow, and failure-mode descriptions.
