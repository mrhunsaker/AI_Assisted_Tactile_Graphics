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
- Data handling and FERPA: [Privacy policy and data-flow diagram](privacy.md)
- Quality evaluation: [Dataset, metrics and review protocol](evaluation.md)
- Interface accessibility: [Accessibility guide](accessibility.md)
- Code changes: [Development guide](development.md)

## End-to-end overview

```mermaid
flowchart TD
    A["Upload raster or SVG"] --> B{"Input type"}
    B -->|"Raster"| C["Local Pillow normalization"]
    C --> D["Optional OpenCV geometry + PaddleOCR"]
    D --> E["Human OCR review"]
    E --> F{"Explicit Florence-2 action?"}
    F -->|"Yes"| G["Local unverified region captions and boxes"]
    F -->|"No"| H["Analysis context"]
    G --> H
    B -->|"SVG"| I["Safe XML parse; skip raster analysis"]
    H --> J{"Choose output route"}
    I --> J
    J -->|"LLM"| K["Prompt, source payload and guidance"]
    K --> L["Configured LiteLLM provider"]
    L --> M["Extract SVG"]
    J -->|"Raster only: SlimSAM"| N["Local point-prompted segmentation"]
    N --> O["Assemble editable SVG"]
    M --> P["Shared SVG safety gate"]
    O --> P
    P --> Q["Python structural validation"]
    Q --> R["Preview, report and export eligibility"]
    R --> S["Human review and physical proof"]
    R -->|"LLM refinement"| K
```

## Processing boundaries

- **Local raster analysis:** Pillow normalization, optional OpenCV geometry, and RapidOCR/PaddleOCR run on the application host. OCR and geometric findings are advisory.
- **Optional Florence-2:** explicitly triggered local dense-region captioning adds unverified descriptions and approximate boxes. It does not generate tactile labels or geometry.
- **LLM generation:** LiteLLM sends a bounded raster derivative and optional edge preview, or SVG markup as text, to the configured provider. Hosted-provider privacy and retention terms apply.
- **SlimSAM generation:** a separate explicit route for raster input only. It performs point-prompted segmentation locally and does not call the configured LLM provider.
- **Shared output checks:** both output routes pass through the SVG active-content safety gate and Python structural validator. Structural errors block download; warnings alone do not.

## Standards and accessibility disclaimer

Prompt guidance and machine checks are aids, not certification. They do not certify BANA compliance, UEB transcription, tactile legibility, accessibility of the figure content, or embosser suitability. A qualified transcriber and tactile-graphics reviewer must inspect the output, and the final physical production must be test-embossed and evaluated with tactile readers.

## Scope

The application supports JPG/JPEG, PNG, BMP, and SVG uploads. The original upload is retained unchanged in a temporary page workspace. Raster preprocessing and OCR are local; SVG input skips raster analysis and is passed as markup text to the LLM route. Florence-2 and SlimSAM are optional local model routes, each requiring explicit user action. The LLM route uses the configured provider; it is not inherently local. Both SVG output routes share the same safety gate and structural validator. See the detailed guides for model, data-flow, trust-boundary, and failure-mode descriptions.
