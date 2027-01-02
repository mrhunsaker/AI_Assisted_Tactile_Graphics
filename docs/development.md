# Development guide

## 1. Environment

Use Python 3.12.x for the configured ROCm 6.3 PyTorch wheels. For the Python app and tests:

```bash
uv sync --extra dev --extra vision --extra rocm
```

Add `--extra semantic` and/or `--extra slimsam` only when developing those optional model paths. For CPU model tests, use `--extra cpu` instead of `--extra rocm`; the two extras are mutually exclusive.

Node.js 24 or newer is required for Node validator and Playwright accessibility tests. Documentation dependencies are in the `docs` extra.

## 2. Repository map

| Path | Purpose |
|---|---|
| app/main.py | NiceGUI page, session state, upload/generation orchestration, project capture/restore, and downloads |
| app/config.py | Environment-backed provider/model/host/port settings |
| app/preprocess.py | Pillow, optional OpenCV and PaddleOCR local analysis |
| app/semantic.py | Lazy optional Florence-2 local region captioning and OCR overlap hints |
| app/slimsam.py | Lazy local SlimSAM point-prompted segmentation and SVG assembly |
| app/torch_device.py | AMD ROCm-only accelerator detection with CPU fallback |
| app/llm.py | Image preparation, LiteLLM prompt and streaming generation |
| app/svg_safety.py | SVG active-content and external-reference rejection |
| app/validator.py | Adapter to Python validator |
| app/ueb.py | Optional Liblouis UEB Grade 1/2 translation and Unicode/Braille ASCII conversion |
| app/companion.py | Draft Markdown UEB transcription-review worksheet |
| app/companion_document.py | Semantic HTML companion document, SVG Braille extraction, completeness and parity validation |
| app/project_store.py | Versioned ZIP archives, SHA-256 integrity checks, bounded archive parsing, and revision snapshots |
| app/ocr_benchmark.py | Local manifest-driven OCR text benchmark |
| app/quality_metrics.py | Deterministic OCR, segmentation, Braille sequence and SVG validation metrics |
| app/evaluation_dataset.py | Reproducible generation of synthetic, non-student OCR fixtures |
| app/privacy.py | Enforces local-only LLM destination policy unless provider mode is explicitly enabled |
| validate_tactile_svg.py | Standalone Python structural validator |
| validate-tactile-svg.ts | Standalone Node XML validator |
| prompts/generate-tactile-graphics-standards.json | Machine-readable generation guidance |
| tests/ | Python and Node regression tests |
| docs/ | User, operator, architecture and developer documentation |
| mkdocs.yml | MkDocs configuration |
| zensical.toml | Zensical configuration |

See the [quality evaluation guide](evaluation.md) for the versioned synthetic fixture set and reproducible metric commands. See [privacy.md](privacy.md) for the local-only LLM egress policy and provider payload map.\n\n## 3. Run tests and static checks

```bash
uv run python -m compileall -q app validate_tactile_svg.py
uv run pytest -q
uv run ruff check app validate_tactile_svg.py tests
npm install
npm test
```

The GitHub Actions CI workflow runs Python 3.12 compilation, pytest, Ruff, Python dependency auditing, dependency-resolution checks, Node 24 validator tests, and rendered UI accessibility/keyboard checks. The separate documentation workflow builds MkDocs and Zensical and deploys the Zensical site from `main`.

Unit tests mock PaddleOCR where appropriate. Semantic unit tests cover region normalization and geometric OCR overlap hints without loading model weights. Ordinary CI does not run full Florence-2 or SlimSAM inference; real-checkpoint smoke tests are opt-in CPU or AMD ROCm jobs. Unit and smoke tests do not establish real-world OCR accuracy, localization performance, semantic correctness, or tactile quality.

### Optional real-model smoke tests

The model checkpoints are intentionally not downloaded or executed in ordinary CI. To verify the actual SlimSAM and Florence-2 checkpoints on a machine with sufficient memory and network access:

```bash
uv sync --extra dev --extra cpu --extra slimsam --extra semantic
TACTILE_RUN_MODEL_SMOKE=1 uv run pytest -q -s tests/test_model_smoke.py
```

For AMD GPU inference, replace `--extra cpu` with `--extra rocm` on a Linux host with a compatible AMD GPU and ROCm 6.3 driver/runtime. Verify the runtime with `uv run python -c 'import torch; print(torch.version.hip, torch.cuda.is_available())'`. The CI workflow also offers `run_rocm_model_smoke`, which requires a self-hosted Linux x64 runner labelled `amd-rocm`; a skipped hardware job is not a successful hardware test.

These commands download the pinned model code and weights from Hugging Face on first use and run inference locally. Florence-2 uses Transformers `trust_remote_code=True` and is pinned to revision `f6c1a25888ffc1d945ee8a1a77ac833c7303d46e`; SlimSAM is pinned to `79c09c1ce6b4ae51f00634ed171d9b8e888f6911`. Revision pinning prevents a moving branch from silently changing downloaded code or weights, but it is not a substitute for reviewing model repository custom code. Smoke tests verify that inference executes, not segmentation quality or tactile correctness.

## Dependency lockfiles

The project uses Python and Node dependencies. The source manifests define compatible version ranges, but reproducible installs require the generated `uv.lock` and `package-lock.json` files.

To generate or refresh both lockfiles, run the **Refresh dependency lockfiles** workflow from the GitHub Actions tab. It resolves the Python project (including optional extras) with uv and the Node dependency tree with npm, then opens a pull request containing only the lockfiles. Review that PR before merging; dependency resolution may update transitive packages.

After the lockfiles are merged, CI should install from them using `uv sync --locked` (with relevant extras) and `npm ci`. Do not hand-edit lockfiles or claim an install is reproducible while either lockfile is absent.

## Security checks

See [Security and dependency governance](security-governance.md) for dependency auditing, vulnerability exception policy, secret scanning, CodeQL, and the release checklist. Run the Python dependency audit locally with:

```bash
uv run --with pip-audit python scripts/run_dependency_audit.py
```

The audit accepts only exact package/version/advisory combinations in `security/vulnerability_exceptions.json`. Expired, stale, or broadened exceptions fail CI. Node dependency advisories are checked by the security workflow and dependency review.

## 4. Build documentation

```bash
uv sync --extra docs
uv run mkdocs build --strict --clean
uv run zensical build --clean
```

Use `uv run mkdocs serve` or `uv run zensical serve` for local preview. Both documentation configurations are maintained and validated in CI.

## 5. Engineering conventions

- Keep the uploaded original immutable; create derivatives for preprocessing and provider payloads.
- Treat OCR, source labels, SVG markup, and provider responses as untrusted data.
- Keep prompt text and source content distinct from instructions.
- Preserve graceful failure for optional CV/OCR dependencies and model routes.
- Keep provider credentials out of source, fixtures, logs, and documentation.
- Add regression tests for security checks, archive traversal/size/integrity limits, and parser edge cases.
- Project archives are untrusted input: do not extract archive members directly to disk; keep schema, path, decompression, hash, and application-level content validation in place.
- Document the difference between a machine-checkable property and a human tactile judgment.
- Never describe a generated result or validator pass as BANA certification.
- Avoid committing private source images or personal information.

## 6. Contribution workflow

1. Open or link an issue for substantial changes.
2. Work on a focused feature branch.
3. Add tests and update the relevant user/developer documentation.
4. Run the Python, Ruff, Node, accessibility, and documentation checks applicable to the change.
5. Describe test coverage, limitations, screenshots if safe, and known risks in the pull request.

See [CONTRIBUTING.md](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/blob/main/CONTRIBUTING.md) and [SECURITY.md](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/blob/main/SECURITY.md).
