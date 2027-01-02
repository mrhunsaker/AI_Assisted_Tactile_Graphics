# Implementation Roadmap

This file is the project-level delivery plan for closing the functional gaps identified in the implementation audit. Work is delivered in priority order. Each independently reviewable feature is developed on its own `feat/` branch and submitted as a pull request against `main`. Do not merge feature branches automatically; maintainers review and merge each PR.

## Delivery principles

- Preserve the existing raster, SVG, LLM-provider, Florence-2, and local SlimSAM routes unless a feature explicitly changes their contract.
- Keep CPU and AMD ROCm support first-class; do not introduce an NVIDIA-only dependency or runtime path.
- Make physical output constraints deterministic and testable in code, not merely prompt instructions.
- Keep generated SVGs safe, structurally valid, and reviewable before download.
- Prefer local-first processing and explicit opt-in for heavyweight model inference.
- Add regression tests and update user/developer documentation with each feature.
- Distinguish implemented behavior from optional hardware/model paths that cannot be exercised in ordinary CI.

## Priority-ordered work

Status values: **Planned**, **In progress**, **PR open**, **Merged**, **Blocked**.

| Priority | Feature branch | Scope | Acceptance criteria | Status |
|---|---|---|---|---|
| P0 | `feat/implementation-roadmap` | This roadmap and delivery policy | Roadmap committed at repository root; work order and acceptance criteria visible | Merged (#43) |
| P1 | `feat/physical-output-validation` | Deterministic physical/device validation and companion-document parity | Enforce configured dimensions, scale, spacing, Braille geometry, margins, and device profile constraints in shared validators; UI passes companion text to parity checks; actionable errors and warnings; unit/UI regression tests | Merged (#44) |
| P1 | `feat/reproducible-dependencies` | Dependency and CI reproducibility | Refresh and verify `uv.lock`; add and commit npm lockfile; use `uv sync --locked` and `npm ci`; resolve dependency metadata drift and document reproducible setup | Merged (#45) |
| P2 | `feat/interactive-segmentation-editor` | Human-in-the-loop segmentation prompts | Add positive/negative point and box prompts, manual-only regions, and accessible prompt management; test bounds and prompt serialization | Merged (#46) |
| P2 | `feat/mask-refinement-tools` | Interactive mask preview and refinement | Add mask preview, paint/erase brush strokes, split/merge, undo/reset, and keyboard-accessible controls; test mask edits and mask-to-SVG conversion | Merged (#47) |
| P2 | `feat/ocr-label-editor` | Manual OCR and semantic label correction | Let users edit, add, remove, and reposition text/labels and associate labels with regions; manual input works when OCR is absent; preserve source coordinates and provide tests | Merged (#48) |
| P2 | `feat/tactile-geometry-editor` | Geometry and layout refinement | Provide controlled editing of tactile line/point/area properties, spacing, scale, and placement; enforce profile constraints during edits; support undo/reset and validation feedback | Merged (#49) |
| P3 | `feat/ueb-translation` | Braille translation subsystem | Replace preliminary character mapping with a standards-based, explicitly configured UEB translation pipeline; handle contractions, punctuation, capitalization, numbers, indicators, and grade mode; document dependency/licensing and add reference-vector tests | Merged (#50) |
| P3 | `feat/companion-document` | Complete companion document and accessible descriptions | Generate a usable semantic HTML companion document with title, overview, key, reading order, labels, tactile conventions, and long description; validate saved UEB parity against SVG; export alongside tactile output | Merged (#51) |
| P4 | `feat/project-persistence` | Persistent projects, archives, and revision history | Save/load a versioned project bundle containing source, settings, editable annotations, SVG, companion document, and provenance; validate archive paths/sizes; provide revisions and rollback | Merged (#52) |
| P4 | `feat/input-format-expansion-completion` | Input formats and batch workflows | Add robust multipage PDF and TIFF/WebP support plus batch processing; preserve page order and per-page settings/results; bound memory and reject malformed/oversized inputs | Merged (#54; optional PDF extra completed below) |
| P5 | `feat/quality-evaluation-privacy` | Evaluation dataset, quality metrics, and privacy controls | Establish a versioned synthetic/redistributable fixture set; report OCR CER/WER and token metrics, segmentation IoU/Dice, exact Braille sequence accuracy, SVG structural status, and a human tactile-review rubric; add regression tests and reproducible commands without requiring GPU hardware; enforce local-only LLM egress by default and document hosted-provider data flows and FERPA boundary | Merged (#55) |
| P5 | `feat/security-governance` | Security and dependency governance | Replace broad vulnerability suppressions with package/version-scoped, expiring exceptions; add Python/Node dependency and secret scanning; add CodeQL analysis; document threat boundaries, response workflow, and release checks | Merged (#56) |
| P6 | `feat/batch-input-contracts` | Strict batch input validation | Reject malformed record shapes, non-string or unsafe filenames, non-byte payloads, and oversized names before decoding; preserve per-document isolation for malformed file contents; add regression tests | In progress |
| P5 | `feat/locked-pdf-extra` | Declare PDFium as a reproducible optional dependency | Add a `pdf` optional extra, regenerate and commit `uv.lock`, switch PDF smoke tests to the locked extra, and verify `uv sync --locked --extra pdf` plus the existing raster-only default install | Merged (#57, #58) |

## Implementation sequence and dependencies

1. **P1 correctness foundation.** Implement deterministic physical constraints and companion parity first. This establishes the acceptance gate used by all subsequent editors and generation routes.
2. **P1 reproducibility.** Lock Python and JavaScript dependencies and make CI consume the committed locks. Do not combine dependency churn with functional feature PRs.
3. **P2 editing workflow.** Implement segmentation prompts first, then OCR/label editing, then tactile geometry editing. Each editor should use a shared, serializable project-state model and must not bypass SVG safety or validation.
4. **P3 language and accessibility.** Implement standards-based UEB translation before generating final Braille labels; then produce the complete companion document and long descriptions with SVG parity checks.
5. **P4 project lifecycle and throughput.** Add persistent project bundles and revision history before batch processing so batch outputs can be saved and audited consistently.
6. **P5 quality and governance.** Add versioned, non-sensitive evaluation fixtures and reproducible metrics, then consolidate benchmark reporting and security-governance work. Local-only LLM routing is the default; hosted-provider submission requires explicit opt-in and must not be used for protected student records.
7. **PDF dependency completion.** Keep PDFium optional, but declare it in project metadata and the lockfile, and have CI install and exercise the locked extra without adding its binary dependency to raster-only installations.
8. **Batch input hardening.** Validate batch record structure and metadata before decoding; isolate corrupt document contents without allowing malformed API inputs to bypass aggregate resource limits.

## Pull request requirements

Every feature PR must:
- target `main` and use a dedicated `feat/<feature-name>` branch;
- state scope, non-goals, user-visible behavior, and migration/compatibility impact;
- include unit tests and integration/UI tests appropriate to the change;
- run relevant CI checks and report skipped model/hardware tests explicitly;
- update documentation and this roadmap's status;
- avoid unrelated refactors and avoid merging other feature branches implicitly.

## Definition of done

A feature is complete only when its acceptance criteria are met, automated tests cover both success and failure paths, documentation matches the shipped behavior, generated artifacts remain safe and valid, and the PR reports actual CI results. Hardware-specific claims require evidence from the corresponding hardware; skipped tests are not passing tests.
