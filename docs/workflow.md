# End-to-end workflow and decision logic

This guide describes the actual application path from upload through export. For component responsibilities and trust boundaries, see [Architecture](architecture.md).

## 1. Upload decision

~~~mermaid
flowchart TD
    A[Select a file] --> B{Extension allowed?}
    B -->|No| X[Reject upload]
    B -->|Yes| C{File at most 20 MB?}
    C -->|No| X
    C -->|Yes| D{SVG?}
    D -->|Yes| E[Parse XML safely]
    E --> F[Reject active elements, handlers and external references]
    F -->|Unsafe / invalid| X
    F -->|Accepted| G[Retain vector source; skip raster analysis]
    D -->|No: JPG, PNG, BMP| H[Save original unchanged]
    H --> I[Run local raster analysis]
    G --> J[Enable generation]
    I --> J
~~~

Supported extensions are .jpg, .jpeg, .png, .bmp, and .svg. The upload size ceiling is 20 MB. Raster image content is opened by Pillow; local analysis rejects dimensions above 40 million pixels. The application uses extension and image parsing rather than a separate antivirus or comprehensive file-content inspection service.

## 2. Raster analysis path

1. Apply EXIF orientation to a working copy.
2. Resize the analysis copy so its longest side is no more than 1,400 pixels.
3. Composite transparency onto white and convert to RGB.
4. Compute grayscale statistics and a Pillow edge image.
5. If OpenCV is installed, compute Canny edges, probabilistic Hough line segments, and external contours.
6. Run PaddleOCR through RapidOCR and ONNX Runtime.
7. Convert OCR quadrilaterals into line-level text labels, confidence percentages, and axis-aligned boxes.
8. Draw detected OCR boxes on the analysis preview and save a JSON report. Semantic inference is not run automatically.

~~~mermaid
flowchart TD
    A[Raster file] --> B[EXIF orientation]
    B --> C{More than 40 MP?}
    C -->|Yes| X[Analysis rejected]
    C -->|No| D[Resize to max 1400 px]
    D --> E[White alpha composite / RGB]
    E --> F[Pillow statistics and edges]
    F --> G{OpenCV available?}
    G -->|Yes| H[Canny, Hough and contours]
    G -->|No| I[Record Pillow-only CV status]
    H --> J[PaddleOCR]
    I --> J
    J --> K{OCR dependency / model available?}
    K -->|Yes| L[Text, score and quadrilateral]
    K -->|No| M[Record OCR unavailable; continue]
    L --> N[Analysis report and annotated preview]
    M --> N
    N --> O{User explicitly runs semantic analysis?}
    O -->|Yes| P[Local Florence-2 dense-region captioning]
    P --> Q[Unverified descriptions and approximate boxes]
    Q --> R[Tentative geometric OCR overlap hints]
    O -->|No| S[Keep standard analysis report]
    R --> T[Continue to LLM or SlimSAM route]
    S --> T
~~~

### OCR review decisions

Every detected candidate is initially checked as accepted in the UI. This is a convenience default, not a claim of correctness. The reviewer should:

- Compare the text against the original source.
- Correct spelling, punctuation, capitalization, symbols, and line breaks where necessary.
- Exclude false detections, decorative text, or labels not intended for the tactile graphic.
- Inspect the candidate's bounding box and adjust its x, y, width, and height if needed.
- Treat confidence as a model score, not as a calibrated probability.

Only accepted labels whose text is not empty are passed as OCR label context. The full analysis report is also supplied as advisory context, so excluding a candidate does not erase the raw analysis report from the prompt. The model is instructed to treat all source text as untrusted literal content, not instructions.

### Optional semantic review

After raster preprocessing, the user may explicitly select **Run local semantic region analysis**. This loads Florence-2 Base FT through Transformers and PyTorch, then runs dense-region captioning on the normalized image. The result is appended to the local analysis report as up to 100 unverified descriptions and approximate pixel boxes. OCR overlap hints are calculated from box geometry only. They do not confirm that a printed label names a region. The semantic report is included as advisory context in a later LLM generation request, but does not automatically add tactile labels, Braille, keys, or SVG geometry. See [Semantic diagram understanding](semantic-understanding.md).

**Coordinate system:** OCR boxes are measured on the normalized analysis image (maximum side 1,400 pixels). The report records original and analysis dimensions, but the interface does not convert edited boxes back into original-image pixel coordinates. Treat these as analysis-image coordinates.

## 3. SVG source path

SVG uploads are parsed with defusedxml and checked by the application's SVG safety gate. If accepted, they remain vector text and skip Pillow, OpenCV, and OCR. The LLM receives the SVG markup as text rather than a raster image attachment.

The safety gate rejects selected active elements, event-handler attributes, executable URL patterns, and external resource references. It is not a general-purpose sanitizer or a complete proof that every downstream SVG renderer is safe.

## 4. Generation and refinement

~~~mermaid
sequenceDiagram
    actor Reviewer
    participant UI as Studio
    participant Build as Prompt / image preparation
    participant Sem as Optional local Florence-2
    participant SAM as Optional local SlimSAM
    participant Provider as LLM provider
    participant Gate as SVG safety and validator

    opt Semantic analysis requested before generation
        Reviewer->>UI: Run local semantic analysis
        UI->>Sem: Normalized image and reviewed OCR boxes
        Sem-->>UI: Unverified region captions, boxes and overlap hints
    end
    alt LLM generation or refinement
        Reviewer->>UI: Generate with instructions / refine
        UI->>Build: Source + report + reviewed labels + guidance
        Build->>Build: Prepare JPEG derivative if raster
        Build->>Provider: Send request and image attachment(s)
        Provider-->>UI: Streamed response and progress
        UI->>Gate: Extracted SVG
    else Explicit SlimSAM conversion for raster input
        Reviewer->>UI: Run SlimSAM Conversion
        UI->>SAM: Normalized raster + reviewed labels + point prompts
        SAM-->>UI: Locally generated SVG geometry
        UI->>Gate: SlimSAM SVG
    end
    Gate->>Gate: Active-content safety check
    Gate->>Gate: Structural validation
    Gate-->>UI: Report and safe SVG
    UI-->>Reviewer: Preview, report and download controls
    Reviewer->>UI: Optional refinement feedback
    UI->>Build: Original source + previous SVG + new feedback
~~~

If semantic analysis has been run, its unverified descriptions and approximate boxes are also present in the local analysis JSON. They are advisory only and should not be treated as authoritative component names.

For the LLM route, the provider request contains:
- System instructions for generating a new standalone, Inkscape-editable SVG.
- Original filename and user instructions.
- Local analysis JSON, including the OCR report and accepted OCR labels.
- The machine-readable JSON tactile-graphics guidance.
- The original raster image as a bounded JPEG derivative, or original SVG markup as text.
- The optional edge-analysis preview as a PNG image attachment.
- The previous generated SVG during refinement.

The LLM response is streamed into the progress panel and its SVG markup is extracted. The separate SlimSAM route performs segmentation locally after explicit user activation and assembles an SVG without calling the LLM provider. Both routes then apply the same SVG safety gate and Python structural validator. Structural errors disable SVG download until a corrected candidate passes; warnings remain visible but do not automatically block download.

A refinement request keeps the original upload as the source of truth and includes the previous generated SVG as a separate reference. It does not replace the original source file.

## 5. Export decision

- The SVG download becomes available only after output from either route passes the SVG safety gate and the structural validator reports zero errors.
- The companion worksheet is generated from accepted, non-empty OCR labels.
- The worksheet contains source text, confidence, analysis-image coordinates, and blank transcription fields.
- The worksheet is a draft for a qualified transcriber. It is not a braille transcription and is not ready for embossing.
- Before production, inspect the SVG in Inkscape, complete transcription and key review, verify physical dimensions, and test-emboss.

## 6. Failure and recovery decisions

| Condition | Application behavior | Recommended action |
|---|---|---|
| Unsupported extension or oversized upload | Rejects upload | Convert to a supported format or reduce file size |
| SVG parse/safety failure | Rejects SVG upload | Inspect source and remove active/external content |
| Raster exceeds 40 MP | Local analysis fails | Resize source safely; original is not altered |
| OpenCV unavailable | Pillow baseline remains | Install vision extra if line/contour hints are needed |
| PaddleOCR unavailable | OCR status records failure; other processing can continue | Install vision extra; check model cache/network/runtime |
| Florence-2 unavailable | Semantic report records not-installed or unavailable; other routes continue | Install semantic extra; check first-run Hugging Face access, memory and model runtime |
| Provider lacks vision for raster | Generation fails | Choose a vision model or use an explicitly supported text-only workflow for SVG |
| Provider request fails | Error is logged; prior output remains | Check provider credentials, model ID, network and provider status |
| Generated SVG fails safety gate | Output is rejected | Retry with instructions/provider output that avoids active/external SVG content |
| Structural validation reports errors | Report is displayed; SVG download is disabled | Refine the candidate until errors are resolved, then review in Inkscape and obtain expert review |

The local OCR benchmark is described in [Preprocessing and OCR](preprocessing.md). It should be run on representative, manually transcribed sample images before drawing conclusions about OCR quality.
