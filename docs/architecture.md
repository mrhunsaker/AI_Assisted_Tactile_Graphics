# System architecture

## 1. System purpose and boundaries

The application is a single-process NiceGUI web application. It coordinates local image analysis, a configured LLM provider through LiteLLM, SVG safety checks, structural validation, and downloads. It is not a drawing editor, a braille transcription engine, an embosser driver, or a standards-certification system.

The browser UI is built in app/main.py. Each browser page invocation creates a workspace directory and a session-local state dictionary. There is no database, user account system, project persistence service, or background job queue.

## 2. Component map

~~~mermaid
flowchart LR
    Browser[Browser / NiceGUI UI] <--> Main[app/main.py]
    Main --> Config[app/config.py]
    Main --> Pre[app/preprocess.py]
    Main --> Sem[app/semantic.py]
    Sem --> Florence[Florence-2 Base FT]
    Main --> SlimSAM[app/slimsam.py]
    SlimSAM --> SAM[SlimSAM / Transformers SAM]
    Florence --> Torch[Transformers and PyTorch]
    SAM --> Torch
    Pre --> Pillow[Pillow]
    Pre -. optional .-> CV[OpenCV and NumPy]
    Pre --> Rapid[RapidOCR]
    Rapid --> ONNX[ONNX Runtime]
    Main --> LLM[app/llm.py]
    LLM --> Lite[LiteLLM]
    Lite --> Provider[Ollama / OpenAI / Anthropic / Gemini / OpenRouter]
    Main --> Safe[app/svg_safety.py]
    Main --> Validator[app/validator.py]
    Validator --> PyValidator[validate_tactile_svg.py]
    Main --> Worksheet[app/companion.py]
    Bench[app/ocr_benchmark.py] --> Pre
    Standards[prompts/*.json] --> LLM
    Standards --> PyValidator
    Node[validate-tactile-svg.ts] --> XML[fast-xml-parser]
~~~

### Component responsibilities

| Component | Responsibility | Important boundary |
|---|---|---|
| app/main.py | UI, per-page state, upload handling, orchestration, progress and downloads | Does not perform OCR or provider API implementation itself |
| app/config.py | Reads provider, model, host and port settings | Does not manage secrets beyond environment loading |
| app/preprocess.py | Pillow normalization, optional OpenCV geometry, PaddleOCR execution and report creation | Best-effort analysis; source upload is not modified |
| app/semantic.py | Lazy Florence-2 dense-region captioning, bounding-box normalization and tentative OCR overlap hints | Explicit opt-in only; results are unverified and do not create labels |
| app/slimsam.py | Explicit local SlimSAM point-prompted segmentation and editable SVG assembly | Loaded only after the user selects the SlimSAM action; model inference is local |
| app/llm.py | Provider image derivative, prompt assembly, LiteLLM streaming and SVG extraction | Does not certify the generated SVG |
| app/svg_safety.py | Rejects selected active SVG content and external references | Conservative gate, not a sanitizer |
| app/validator.py | Re-exports the Python validator API | Thin adapter |
| validate_tactile_svg.py | Standalone Python structural and approximate geometry checks | Machine-checkable subset only |
| validate-tactile-svg.ts | Node XML-oriented validator | Different rule coverage from Python |
| app/companion.py | Creates a transcription-review worksheet from accepted labels | Does not transcribe braille |
| app/ocr_benchmark.py | Evaluates OCR text overlap on a local labelled manifest | No localization or production-quality metric |

## 3. Request and data-flow sequence

~~~mermaid
sequenceDiagram
    actor User
    participant UI as NiceGUI / main.py
    participant Prep as preprocess.py
    participant OCR as RapidOCR / ONNX
    participant Sem as semantic.py / Florence-2
    participant SAM as slimsam.py / SlimSAM
    participant LLM as llm.py / LiteLLM
    participant Model as Configured provider
    participant Safe as SVG safety
    participant Val as Python validator

    User->>UI: Upload source file
    UI->>UI: Check extension and 20 MB limit
    alt Raster image
        UI->>Prep: Analyze in worker thread
        Prep->>Prep: EXIF, alpha, resize, Pillow statistics
        opt OpenCV installed
            Prep->>Prep: Canny, Hough lines, contours
        end
        Prep->>OCR: Run default PaddleOCR pair
        OCR-->>Prep: Text, confidence, quadrilaterals
        Prep-->>UI: Report, preview and candidate labels
        User->>UI: Correct / include / exclude labels
        opt Explicit semantic-analysis action
            UI->>Sem: Normalized raster and OCR boxes
            Sem->>Sem: Lazy-load Florence-2; dense-region captioning
            Sem-->>UI: Unverified descriptions, boxes and geometric OCR hints
        end
    else SVG source
        UI->>UI: Parse XML and apply SVG safety gate
        UI->>UI: Retain SVG as vector text; skip raster OCR
    end
    alt LLM generation or refinement
        User->>UI: Generate or refine
        UI->>LLM: Original, analysis, accepted labels, guidance, instructions
        LLM->>LLM: Prepare bounded raster derivative if needed
        LLM->>Model: Stream request
        Model-->>LLM: Streaming text / SVG response
        LLM-->>UI: Extract SVG markup
    else Explicit SlimSAM conversion for raster input
        User->>UI: Run SlimSAM Conversion
        UI->>SAM: Normalized image, reviewed labels, point prompts
        SAM-->>UI: Locally generated SVG geometry
    end
    UI->>Safe: Reject unsafe active content / references
    Safe-->>UI: Safe to continue or raise error
    UI->>Val: Structural validation
    Val-->>UI: Errors, warnings and metrics
    UI-->>User: Preview, report, SVG and companion worksheet
~~~

## 4. Session state and lifecycle

A page creates a temporary workspace and a state dictionary containing:

| State key | Meaning |
|---|---|
| original | Path to the immutable uploaded source |
| name | Original upload filename |
| svg | Latest generated SVG string, or null before generation |
| iteration | Successful generation iteration counter |
| busy | Whether a generation/refinement request is active |
| analysis_report | Structured local analysis findings, including optional semantic suggestions |
| analysis_preview | Path to the edge-analysis preview |
| preprocessing | Whether upload or explicit semantic analysis is active |
| reviewed_labels | OCR candidate text, confidence, geometry and accepted flag |
| companion | Latest companion worksheet text |

The upload handler rejects replacement while preprocessing or generation is active. A new accepted upload resets the generated SVG, iteration, OCR review and companion worksheet. Refinement is enabled only after an SVG exists. A failed generation does not increment the iteration or replace the previously stored SVG.

~~~mermaid
stateDiagram-v2
    [*] --> Empty
    Empty --> Preprocessing: Valid upload
    Preprocessing --> Ready: Analysis complete
    Preprocessing --> Ready: Analysis unavailable / SVG skipped
    Ready --> SemanticAnalysis: Run local semantic analysis
    ReadyWithOutput --> SemanticAnalysis: Run local semantic analysis
    SemanticAnalysis --> Ready: Suggestions or reported error
    SemanticAnalysis --> ReadyWithOutput: Suggestions or error; prior output retained
    Ready --> Generating: Generate
    Ready --> SlimSAMConversion: Run SlimSAM Conversion
    SlimSAMConversion --> ReadyWithOutput: SVG returned
    SlimSAMConversion --> Ready: Model / safety error
    Generating --> ReadyWithOutput: Safe SVG returned
    Generating --> Ready: Provider / safety error
    ReadyWithOutput --> Refining: Refine
    Refining --> ReadyWithOutput: New safe SVG returned
    Refining --> ReadyWithOutput: Error; prior SVG retained
    ReadyWithOutput --> Preprocessing: Replace source
~~~

The application uses a temporary directory per browser page. It does not provide a project-save or recovery mechanism. Do not treat the workspace as durable storage.

## 5. Trust boundaries and data handling

| Data | Processing location | Sent to configured LLM provider? |
|---|---|---|
| Original raster upload | Stored in the page workspace; locally analyzed | Yes, as a provider-ready image attachment |
| Normalized raster image | Local Pillow output | No, unless represented indirectly by the separate edge preview |
| OCR candidates | Local inference and browser review | Accepted, non-empty labels are included in the prompt |
| Semantic descriptions and boxes | Optional local Florence-2 inference and review | Included as advisory analysis JSON if later generating SVG; not sent separately to provider |
| Analysis report | Local JSON structure | Yes, as advisory prompt context |
| Edge-analysis preview | Local PNG | Yes, as a secondary image attachment |
| Original SVG upload | Parsed and safety-checked locally | Yes, as SVG text |
| Generated SVG | Returned by provider, then safety-checked and validated locally | It originated from the provider |
| API credentials | Environment / local .env | Used by provider client; never intentionally embedded in prompt |

The prompt preview displays the assembled text prompt. It does not embed image bytes or reveal hidden model reasoning. Provider privacy, retention, and processing terms apply to any source or preview image sent to a hosted provider. Ollama may run locally, depending on its configuration.

## 6. Image-size controls

| Stage | Limit / behavior |
|---|---|
| Upload | 20,000,000 bytes |
| Local raster analysis | Rejects more than 40,000,000 source pixels |
| Local analysis working image | Longest side at most 1,400 pixels |
| Provider raster derivative | Longest side at most 2,048 pixels |
| Provider JPEG derivative | At most 4,000,000 bytes, otherwise generation preparation fails |
| OCR labels | At most 100 candidate records |

The provider derivative is EXIF-corrected, converted to RGB, transparent pixels are composited onto white, and the result is encoded as JPEG. The original upload is not overwritten.

## 7. Failure behavior

- OpenCV missing: Pillow baseline and OCR can still run; line and contour analysis is omitted.
- RapidOCR / ONNX / model unavailable: OCR status is recorded as unavailable or not installed; the user can continue with other analysis and original source.
- Florence-2 dependency/model/inference unavailable: semantic status and message are recorded; OCR, LLM generation, and SlimSAM remain available.
- SVG input: raster analysis and OCR are skipped.
- Provider text-only model with raster input: generation fails explicitly when LLM_SUPPORTS_VISION is false.
- Provider error or malformed response: error is logged; no new SVG is committed to session state.
- SVG safety rejection: generation is rejected before the structural report and download are updated.
- Structural validation findings: displayed as a report. Structural errors disable SVG download for both generation routes; the candidate remains available for refinement or inspection. Warnings alone do not block download.

## 8. Operational security

The default bind address is 127.0.0.1 and the default port is 7572. The application does not implement authentication, authorization, CSRF policy, tenant isolation beyond per-page state, or durable audit storage. Do not bind it to a public interface or shared network without adding appropriate authentication, TLS, request limits, and deployment hardening. See [Security](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/blob/main/SECURITY.md).
