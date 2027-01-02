# Installation and operations

## 1. Requirements

| Requirement | Version / detail |
|---|---|
| Python | 3.12.x; the project metadata requires Python 3.12 |
| uv | Current stable release |
| Node.js | 24 or newer, for Node validator and Playwright accessibility tests |
| LLM provider | Ollama, OpenAI, Anthropic, Gemini, or OpenRouter for the LLM generation route |
| Browser | Modern browser with JavaScript enabled |
| Optional local CV/OCR | Install the `vision` extra |
| Optional local model inference | Install `semantic` and/or `slimsam` plus exactly one PyTorch backend |

Python dependencies and extras are declared in `pyproject.toml`. The base application installs NiceGUI, LiteLLM, python-dotenv, defusedxml, and Pillow. The `vision` extra installs RapidOCR, ONNX Runtime, NumPy, and headless OpenCV.

## 2. Clone and install

```bash
git clone https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics.git
cd AI_Assisted_Tactile_Graphics

# AMD ROCm 6.3 on compatible Linux hardware:
uv sync --extra vision --extra rocm

# CPU-only:
# uv sync --extra vision --extra cpu

cp .env.template .env
```

Do not create or activate a separate pip-managed virtual environment before running `uv sync`; uv creates and manages the project environment. For a minimal UI-only install without local OCR/OpenCV, run `uv sync` without the vision extra. Pillow baseline handling remains available, while optional OpenCV and OCR report unavailable/not installed.

For development and tests:

```bash
uv sync --extra dev --extra vision --extra rocm
```

## 3. Optional local model routes

### Florence-2 semantic region analysis

```bash
uv sync --extra vision --extra rocm --extra semantic
```

For CPU-only inference, replace `--extra rocm` with `--extra cpu`. The first explicit semantic-analysis run downloads the Florence-2 model and its Transformers implementation from Hugging Face. Transformers loads the model repository's custom code with `trust_remote_code=True`; review that code and accept the code-execution trust boundary before enabling the feature. Inference runs locally and this stage does not send the image to the configured LLM provider. See [Semantic diagram understanding](semantic-understanding.md).

### SlimSAM local segmentation

```bash
uv sync --extra vision --extra rocm --extra slimsam
```

For CPU-only inference, replace `--extra rocm` with `--extra cpu`. SlimSAM is loaded only when the user selects **Run SlimSAM Conversion**; model weights are not downloaded during installation or upload. See [SlimSAM conversion](slimsam.md).

The `rocm` and `cpu` extras are mutually exclusive. Use uv for these model extras so the explicit PyTorch wheel sources in `pyproject.toml` are honored; pip does not read `tool.uv.sources`.

## 4. Optional UEB translation

The studio can translate accepted labels using Liblouis UEB Grade 1 or Grade 2 tables. This route is optional and is installed separately from the core/vision/model dependencies:

~~~bash
# Run after the desired uv sync command
uv pip install -r requirements-ueb.txt
~~~

The pinned `louis-py` 0.3.0 package bundles the pure-Rust `louis-rs` translator and installs `louis-tables` 0.4.4 through its `tables` extra. The bindings are currently classified as beta. `louis-py` is LGPL-2.1-or-later. The table distribution contains tables under both LGPL-2.1-or-later and LGPL-3.0-or-later; the specific UEB Grade 1, UEB Grade 2, and `en-us-brf.dis` tables used by this feature identify LGPL-2.1-or-later. The distribution includes a GPL-3.0 license text because LGPL-3.0 incorporates that license text; it is not a GPL-3.0-only runtime dependency. This preserves the project's restriction against adding a GPL-3-only implementation dependency. Because this optional package is intentionally not part of the core `uv.lock` dependency graph, rerun the command after a later `uv sync` if the environment removes it. The application reports a clear installation error when the translator is unavailable.

UEB output is a machine-generated draft. A qualified transcriber must review source text, grade selection, contractions, indicators, punctuation, capitalization, numbers, technical notation, Braille ASCII, and final tactile layout. The feature does not certify BANA compliance.

## 5. AMD ROCm and CPU-only model runtimes

The `rocm` extra selects the PyTorch ROCm 6.3 wheel index and ROCm Triton package on Linux. Use Python 3.12.x for this wheel set. ROCm requires a compatible AMD GPU, Linux host, and matching AMD driver/runtime; the Python wheel does not install the host driver stack.

For CPU-only inference, replace `--extra rocm` with `--extra cpu`. The application detects ROCm through `torch.version.hip`. ROCm uses PyTorch's legacy `torch.cuda` namespace and `cuda` device string, but NVIDIA CUDA builds are never selected.

Verify the installed runtime:

```bash
uv run python -c 'import torch; print("HIP runtime:", torch.version.hip); print("AMD GPU available:", torch.cuda.is_available())'
```

For a working ROCm accelerator, `torch.version.hip` should report the ROCm runtime and `torch.cuda.is_available()` should be `True`. If HIP is absent or no compatible GPU is available, the application uses CPU.

## 6. Configure the environment

Edit `.env`. Example for local Ollama:

```dotenv
LLM_PROVIDER=ollama
LLM_MODEL=ollama_chat/llama3.2-vision
OLLAMA_API_BASE=http://localhost:11434
HOST=127.0.0.1
PORT=7572
LLM_SUPPORTS_VISION=true
```

For OpenAI, Anthropic, Gemini, or OpenRouter, set `LLM_PROVIDER`, `LLM_MODEL`, and the matching API key. See [Provider configuration](providers.md).

Do not commit `.env`. The application loads it through python-dotenv. Environment variables supplied by the process environment may also be used.

## 7. Start the application

```bash
uv run tactile-diagram-generator
```

Open http://127.0.0.1:7572. `HOST` and `PORT` can be changed through environment variables. The default bind address is localhost. Use the installed console entry point; invoking `uv run app/main.py` directly bypasses the project's startup compatibility setup.

## 8. First-run OCR setup

The first raster analysis initializes RapidOCR. Model files may be downloaded to RapidOCR's local cache on first use, so initial startup can require network access. Later runs reuse the initialized engine in the application process and cached model files. OCR inference runs locally through ONNX Runtime; the OCR image is not sent to a hosted OCR service.

If the runtime cannot load the package, ONNX Runtime, model files, or inference, the report records the OCR failure and generation may continue using the original figure and other available analysis.

## 9. Build and preview documentation

```bash
uv sync --extra docs
uv run mkdocs serve
uv run mkdocs build --strict --clean
uv run zensical serve
uv run zensical build --clean
```

The repository maintains MkDocs and Zensical configurations. GitHub Actions validates both builds; the Zensical site is deployed to GitHub Pages from `main`.

## 10. Troubleshooting

| Symptom | Checks |
|---|---|
| App exits at startup | Verify Python 3.12.x, dependencies, provider setting, and port availability |
| Unsupported provider | `LLM_PROVIDER` must be ollama, openai, anthropic, gemini, or openrouter |
| Provider authentication error | Check the provider-specific key name and account/model access |
| Ollama connection failure | Confirm Ollama is running and `OLLAMA_API_BASE` is reachable |
| Model rejects image content | Select a vision-capable model; check `LLM_SUPPORTS_VISION` |
| OCR says not installed | Run `uv sync --extra vision --extra rocm` (or `--extra cpu` for CPU-only setup) |
| OCR says unavailable | Check ONNX Runtime installation, first-run network/model download, cache permissions, and logs |
| Florence-2 or SlimSAM unavailable | Check the matching optional extra, selected CPU/ROCm backend, Hugging Face access, memory, and logs |
| Analysis fails on large image | Source image exceeds the 40 MP analysis safety limit |
| SVG upload rejected | Inspect XML and remove active elements, event handlers, or external references |
| Node tests fail | Use Node.js 24+, then run `npm install` and `npm test` (`npm ci` after `package-lock.json` is tracked) |
| Accessibility tests fail | Run `npm run test:a11y` after installing Playwright Chromium with `npx playwright install --with-deps chromium` |
| Documentation build fails | Run the strict MkDocs and Zensical build commands above and inspect the first reported error |

## 11. Deployment and privacy

The application has no built-in login, authorization, multi-tenant project store, TLS termination, or durable storage. The default host is `127.0.0.1` for local use. Do not expose the server to the internet or an untrusted LAN without adding authentication, TLS, reverse-proxy hardening, request controls, and operational monitoring.

Hosted providers receive raster source images and the edge-analysis preview. SVG uploads are sent as SVG text. Review the selected provider's retention and privacy terms before using confidential, personal, student, patient, or otherwise sensitive figures. The application does not claim that provider-side data is local or private.

OCR, Florence-2, and SlimSAM inference run on the application host. Their model files may be downloaded from Hugging Face or RapidOCR sources on first use. Temporary workspace files are created for each page session. The application does not implement project persistence, session recovery, or an explicit long-term retention policy. Protect the host and its temporary storage accordingly.
