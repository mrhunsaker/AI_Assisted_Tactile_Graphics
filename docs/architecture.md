# System architecture

## 1. System purpose and boundaries

The application is a single-process NiceGUI web application. It coordinates local image analysis, optional local model inference, a configured LLM provider through LiteLLM, SVG safety checks, structural validation, and downloads. It is an authoring and review aid—not a complete drawing editor, qualified transcription service, embosser driver, or standards-certification system.

The browser UI is implemented in `app/main.py`. Each browser page invocation creates a temporary workspace and session-local state. Explicit project archives provide portable persistence and revision rollback; there is no database, user account system, server-side project repository, or background job queue.

## 2. Component map

```mermaid
flowchart LR
    Browser["Browser / NiceGUI"] <--> Main["app/main.py"]
    Main --> Config["app/config.py"]
    Main --> Pre["app/preprocess.py"]
    Pre --> Pillow["Pillow"]
    Pre -. optional .-> CV["OpenCV / NumPy"]
    Pre --> Rapid["RapidOCR / PaddleOCR"]
    Rapid --> ONNX["ONNX Runtime"]
    Main --> Sem["app/semantic.py"]
    Sem --> Florence["Florence-2"]
    Main --> SAM["app/slimsam.py"]
    SAM --> Slim["SlimSAM / Transformers"]
    Florence --> Torch["PyTorch"]
    Slim --> Torch
    Main --> LLM["app/llm.py"]
    LLM --> Privacy["app/privacy.py"]
    Privacy --> Lite["LiteLLM"]
    Lite --> Provider["Configured provider"]
    Main --> Safe["app/svg_safety.py"]
    Main --> Validator["app/validator.py"]
    Validator --> Py["validate_tactile_svg.py"]
    Node["validate-tactile-svg.ts"] --> XML["fast-xml-parser"]
    Main --> Worksheet["app/companion.py"]
    Main --> Project["app/project_store.py"]
    Bench["app/ocr_benchmark.py"] --> Pre
    Guidance["prompts/*.json"] --> LLM
    Guidance --> Py
```

| Component | Responsibility | Important boundary |
|---|---|---|
| `app/main.py` | UI, per-page state, upload handling, orchestration, progress and downloads | Does not implement OCR or provider API calls itself |
| `app/config.py` | Reads provider, model, host and port settings | Environment-backed configuration |
| `app/preprocess.py` | Pillow normalization, optional OpenCV geometry, PaddleOCR execution and report creation | Local, best-effort analysis; source upload is not modified |
| `app/semantic.py` | Lazy Florence-2 dense-region captioning, bounding-box normalization and tentative OCR overlap hints | Explicit opt-in; local inference; suggestions remain unverified |
| `app/slimsam.py` | Explicit local SlimSAM point-prompted segmentation and editable SVG assembly | Raster-only opt-in route; does not call LiteLLM |
| `app/llm.py` | Provider image derivative, prompt assembly, LiteLLM streaming and SVG extraction | Sends the configured payload to the selected provider; does not certify output |
| `app/privacy.py` | Enforces local-only LLM routing by default | Blocks hosted providers, non-loopback Ollama endpoints, and Ollama cloud models unless provider mode is explicitly enabled |
| `app/svg_safety.py` | Rejects selected active SVG content and external references | Conservative allow/reject gate, not a complete sanitizer |
| `app/validator.py` | Re-exports the Python validator API | Thin adapter |
| `validate_tactile_svg.py` | Standalone Python structural and approximate geometry checks | Machine-checkable subset only |
| `validate-tactile-svg.ts` | Node XML-oriented validator | Different rule coverage from Python |
| `app/ueb.py` | Translates explicitly accepted source labels with Liblouis UEB Grade 1/2 tables into Unicode Braille and Braille ASCII | Optional beta runtime; output requires qualified proofreading |
| `app/companion.py` | Creates a Markdown transcription-review worksheet with source labels and saved UEB draft translations | Does not certify transcription or production readiness |
| `app/companion_document.py` | Builds a semantic, self-contained HTML companion document; extracts SVG Braille runs and validates completeness and saved-translation parity | Requires human-authored descriptive fields; does not certify BANA compliance |
| `app/project_store.py` | Serializes versioned ZIP project archives, hashes all members, validates archive structure, and stores revision snapshots | No filesystem extraction; import limits and schema checks are enforced before application-level validation |
| `app/ocr_benchmark.py` | Evaluates OCR text overlap, CER and WER on a local labelled manifest | No localization or production-quality metric |
| `app/quality_metrics.py` | Computes OCR, segmentation, Braille sequence and SVG validation metrics | Scores are not certification or proof of tactile usability |
| `app/evaluation_dataset.py` | Generates synthetic, non-student OCR fixture images | Fixtures are CC0 and contain no student data |

## 3. End-to-end data flow

```mermaid
flowchart TD
    A["Upload JPG / PNG / BMP / SVG"] --> B["Extension, size and content checks"]
    B --> C{"Input type"}
    C -->|"Raster"| D["Keep original in temporary session workspace"]
    D --> E["Pillow: EXIF, pixel limit, resize, RGB"]
    E --> F["Local statistics and edge preview"]
    E --> G["Optional OpenCV: Canny, Hough, contours"]
    E --> H["RapidOCR / PaddleOCR via ONNX"]
    F --> I["Analysis report and OCR candidates"]
    G --> I
    H --> I
    I --> J["Human edits / accepts / excludes OCR labels"]
    J --> K{"Run Florence-2?"}
    K -->|"Explicit action"| L["Local region captions and approximate boxes"]
    K -->|"Skip"| M["Analysis context"]
    L --> M
    C -->|"SVG"| N["Safe XML parse and SVG safety check"]
    N --> O["Keep SVG markup; skip raster analysis"]
    O --> P{"Select output route"}
    M --> P
    P -->|"LLM"| Q["Prompt + source payload"]
    Q --> R["LiteLLM provider request"]
    R --> S["Extract returned SVG"]
    P -->|"Raster only: SlimSAM"| T["Local point-prompted masks"]
    T --> U["Filter masks and assemble SVG"]
    S --> V["Shared SVG safety gate"]
    U --> V
    V --> W["Python structural validator"]
    W --> X["Preview, report, download eligibility"]
    X --> Y["Human review and physical proof"]
    X -->|"LLM refinement"| Q
```

Raster and SVG input paths intentionally differ. Raster input is analyzed locally; SVG input remains vector markup and skips Pillow, OpenCV, and OCR. Florence-2 is a separate local analysis action. The LLM and SlimSAM routes are mutually distinct generation paths: SlimSAM is available only for raster input and is not part of the default LLM flow.

## 4. Request and route sequence

```mermaid
sequenceDiagram
    actor Reviewer
    participant UI as NiceGUI / main.py
    participant Prep as preprocess.py
    participant OCR as RapidOCR / ONNX
    participant Sem as semantic.py / Florence-2
    participant SAM as slimsam.py / SlimSAM
    participant LLM as llm.py / LiteLLM
    participant Provider as Configured provider
    participant Gate as SVG safety
    participant Val as Python validator

    Reviewer->>UI: Upload source
    alt Raster source
        UI->>Prep: Normalize and analyze
        Prep->>OCR: Local OCR inference
        OCR-->>UI: Candidate text, scores and boxes
        Reviewer->>UI: Review / edit labels
        opt Explicit semantic action
            UI->>Sem: Normalized image and OCR boxes
            Sem-->>UI: Unverified region descriptions and boxes
        end
    else SVG source
        UI->>UI: Parse and safety-check SVG; skip OCR
    end
    alt LLM generation or refinement
        Reviewer->>UI: Generate / refine
        UI->>LLM: Instructions, source, analysis and guidance
        LLM->>Provider: Provider request
        Provider-->>LLM: Streamed response
        LLM-->>UI: Extracted SVG
    else Explicit SlimSAM conversion (raster only)
        Reviewer->>UI: Run SlimSAM Conversion
        UI->>SAM: Raster and geometric point prompts
        SAM-->>UI: Locally assembled SVG
    end
    UI->>Gate: SVG candidate
    Gate-->>UI: Safe candidate or rejection
    UI->>Val: Structural validation
    Val-->>UI: Errors, warnings and metrics
    UI-->>Reviewer: Preview, report and eligible downloads
```

## 5. Session state and lifecycle

A page creates a temporary workspace and a state dictionary containing:

| State key | Meaning |
|---|---|
| `original` | Path to the immutable uploaded source |
| `name` | Original upload filename |
| `svg` | Latest generated SVG string, or null before generation |
| `iteration` | Successful generation iteration counter |
| `busy` | Whether a generation/refinement request is active |
| `analysis_report` | Local analysis findings, including optional semantic suggestions |
| `analysis_preview` | Path to the edge-analysis preview |
| `preprocessing` | Whether upload or explicit semantic analysis is active |
| `reviewed_labels` | OCR candidate text, confidence, geometry and accepted flag |
| `companion` | Latest Markdown UEB review worksheet |
| `companion_document` | Accessible HTML companion document built from authored descriptions and final SVG Braille data |
| `companion_metadata` | User-authored title, overview, long description, reading order, key entries, and tactile conventions |
| `companion_parity_issues` | Saved UEB translations not present in the current SVG Braille layer; blocks SVG and HTML export |
| `project_revisions` | Up to 20 portable revision snapshots, including revision-specific mask and SVG assets | Stored in downloaded project archives; no server-side persistence |
| `project_shared_assets` | Immutable source and analysis assets shared by revisions during restore | In-memory only; cleared when a new source is uploaded |
| `generation_provenance` | Original generation route, configured provider/model when applicable, and generation timestamp | Distinct from the environment used later to save or restore the project |
| `ueb_grade` | Explicitly selected UEB Grade 1 or Grade 2 for the current session |

The upload handler rejects replacement while preprocessing or generation is active. A new accepted upload resets the generated SVG, iteration, OCR review and companion worksheet. Refinement is enabled only after an SVG exists. A failed generation does not increment the iteration or replace the previously stored SVG.

The application uses a temporary directory per browser page. A user can explicitly download a versioned project archive and later restore it; temporary server workspaces remain ephemeral and are not durable storage. Archive integrity checks are not encryption, access control, or a substitute for protecting sensitive source material.

## 6. Trust boundaries and data handling

The application now defaults to `PRIVACY_MODE=local_only`. Before prompt assembly or provider submission, `app/privacy.py` rejects hosted providers, non-loopback Ollama endpoints, and Ollama cloud model identifiers. Hosted provider access requires an explicit `PRIVACY_MODE=provider` opt-in. This routing control is not PII detection or legal certification. See the root [Privacy and data handling policy](privacy.md) for the payload inventory and Mermaid data-flow diagram.

| Data | Processing location | Sent to configured LLM provider? |
|---|---|---|
| Original raster upload | Temporary page workspace; locally analyzed | Yes, as a provider-ready image attachment on the LLM route |
| Normalized raster image | Local Pillow output | Not directly; a separate edge preview may be attached |
| OCR candidates | Local inference and browser review | Accepted, non-empty labels are included in prompt context |
| Florence-2 descriptions and boxes | Optional local inference and review | Included as advisory analysis JSON if the LLM route is subsequently used |
| Analysis report | Local JSON structure | Yes, as advisory prompt context on the LLM route |
| Edge-analysis preview | Local PNG | Yes, as a secondary image attachment on the LLM route |
| Original SVG upload | Parsed and safety-checked locally | Yes, as SVG text on the LLM route |
| SlimSAM model input | Local raster and prompt geometry | No; SlimSAM inference is local |
| Generated SVG | Returned by provider or assembled locally, then checked locally | LLM-originated output came from provider; SlimSAM output does not |
| API credentials | Environment / local `.env` | Used by provider client; not intentionally embedded in prompt |

The prompt preview displays assembled text, not image bytes or hidden model reasoning. Provider privacy, retention, and processing terms apply to source and preview content sent to a hosted provider. Ollama may run locally depending on its deployment.

## 7. Image-size controls

| Stage | Limit / behavior |
|---|---|
| Upload | 20,000,000 bytes |
| Local raster analysis | Rejects more than 40,000,000 source pixels |
| Local analysis working image | Longest side at most 1,400 pixels |
| Provider raster derivative | Longest side at most 2,048 pixels |
| Provider JPEG derivative | At most 4,000,000 bytes, otherwise generation preparation fails |
| OCR labels | At most 100 candidate records |
| Florence-2 regions | At most 100 normalized region records |

The provider derivative is EXIF-corrected, converted to RGB, transparent pixels are composited onto white, and the result is encoded as JPEG. The original upload is not overwritten.

## 8. Failure behavior

- OpenCV missing: Pillow baseline and OCR can still run; line and contour analysis is omitted.
- RapidOCR / ONNX / model unavailable: OCR status is recorded as unavailable or not installed; the user can continue with other analysis and original source.
- Florence-2 dependency/model/inference unavailable: semantic status and message are recorded; OCR, LLM generation, and SlimSAM remain available.
- SlimSAM dependency/model/inference unavailable: conversion reports an error; the independent LLM route remains available.
- SVG input: raster analysis, OCR, and SlimSAM are skipped.
- Provider text-only model with raster input: generation fails explicitly when `LLM_SUPPORTS_VISION` is false.
- Provider error or malformed response: error is logged; no new SVG is committed to session state.
- SVG safety rejection: candidate is rejected before structural report and download state are updated.
- Structural validation findings: errors disable SVG download for both output routes; warnings alone do not.

## 9. Operational security

The default bind address is `127.0.0.1` and the default port is `7572`. The application does not implement authentication, authorization, CSRF policy, tenant isolation beyond per-page state, or durable audit storage. Do not bind it to a public interface or shared network without authentication, TLS, request limits, and deployment hardening. See [Security](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/blob/main/SECURITY.md).
