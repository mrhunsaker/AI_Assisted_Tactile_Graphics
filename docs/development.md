# Development guide

## 1. Environment

Use Python 3.12.x for the configured ROCm 6.3 PyTorch wheels. For the Python app and tests:

~~~bash
python -m venv .venv
source .venv/bin/activate
uv sync --extra dev --extra vision --extra rocm --extra semantic --extra slimsam
~~~

Node.js 24 or newer is required for the Node validator tests. Documentation dependencies are in the docs extra.

## 2. Repository map

| Path | Purpose |
|---|---|
| app/main.py | NiceGUI page, session state, upload/generation orchestration and downloads |
| app/config.py | Environment-backed provider/model/host/port settings |
| app/preprocess.py | Pillow, optional OpenCV and PaddleOCR local analysis |
| app/semantic.py | Lazy optional Florence-2 local region captioning and OCR overlap hints |
| app/llm.py | Image preparation, LiteLLM prompt and streaming generation |
| app/svg_safety.py | SVG active-content and external-reference rejection |
| app/validator.py | Adapter to Python validator |
| app/companion.py | Draft companion transcription worksheet |
| app/ocr_benchmark.py | Local manifest-driven OCR text benchmark |
| validate_tactile_svg.py | Standalone Python structural validator |
| validate-tactile-svg.ts | Standalone Node XML validator |
| prompts/generate-tactile-graphics-standards.json | Machine-readable generation guidance |
| tests/ | Python and Node regression tests |
| docs/ | User, operator, architecture and developer documentation |
| mkdocs.yml | MkDocs configuration |
| zensical.toml | Zensical configuration |

## 3. Run tests and static checks

~~~bash
python -m compileall -q app validate_tactile_svg.py
pytest -q
ruff check app validate_tactile_svg.py tests
npm install
npm test
~~~

The GitHub Actions workflow runs Python 3.12, compilation, pytest, Ruff, and Node 24 XML validator tests. The documentation workflow builds the documentation configurations and deploys the Zensical site from main.

The unit tests mock PaddleOCR where appropriate. Semantic unit tests cover region normalization and geometric OCR overlap hints without loading model weights; CI does not run Florence-2 inference. They verify configuration and data conversion without downloading or executing the full OCR models. CI does not establish real-world OCR accuracy or localization performance.

### Optional real-model smoke tests

The model checkpoints are intentionally not downloaded or executed in ordinary CI. To verify the actual SlimSAM and Florence-2 checkpoints on a machine with sufficient memory and network access:

~~~bash
uv sync --extra cpu --extra slimsam --extra semantic
TACTILE_RUN_MODEL_SMOKE=1 pytest -q tests/test_model_smoke.py
~~~

For AMD GPU inference, replace `--extra cpu` with `--extra rocm` on a Linux host with a compatible AMD GPU and ROCm driver. This command downloads the model code and weights from Hugging Face on first use and runs local inference. Florence-2 currently uses Transformers `trust_remote_code=True`; review the model repository and pin a reviewed revision before using it in a controlled production environment. The smoke tests verify that inference executes, not segmentation quality or tactile correctness.

## Dependency lockfiles

The project uses both Python and Node dependencies. The source manifests define compatible version ranges, but reproducible installs require the generated `uv.lock` and `package-lock.json` files.

To generate or refresh both lockfiles, run the **Refresh dependency lockfiles** workflow from the GitHub Actions tab. It resolves the Python project (including optional extras) with uv and the Node dependency tree with npm, then opens a pull request containing only the lockfiles. Review that PR before merging; dependency resolution may update transitive packages.

After the lockfiles are merged, CI should install from them using `uv sync --locked` (with the relevant extras) and `npm ci`. Do not hand-edit lockfiles or claim an install is reproducible while either lockfile is absent.

## 4. Build documentation

~~~bash
pip install -e '.[docs]'
mkdocs build
zensical build
~~~

Use mkdocs serve or zensical serve for local preview.

## 5. Engineering conventions

- Keep the uploaded original immutable; create derivatives for preprocessing and provider payloads.
- Treat OCR, source labels, SVG markup, and provider responses as untrusted data.
- Keep prompt text and source content distinct from instructions.
- Preserve graceful failure for optional CV/OCR dependencies.
- Keep provider credentials out of source, fixtures, logs, and documentation.
- Add regression tests for security checks and parser edge cases.
- Document the difference between a machine-checkable property and a human tactile judgment.
- Never describe a generated result or validator pass as BANA certification.
- Avoid committing private source images or personal information.

## 6. Contribution workflow

1. Open or link an issue for substantial changes.
2. Work on a focused feature branch.
3. Add tests and update the relevant user/developer documentation.
4. Run the Python, Ruff, Node and documentation checks applicable to the change.
5. Describe test coverage, limitations, screenshots if safe, and known risks in the pull request.

See [CONTRIBUTING.md](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/blob/main/CONTRIBUTING.md) and [SECURITY.md](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/blob/main/SECURITY.md).
