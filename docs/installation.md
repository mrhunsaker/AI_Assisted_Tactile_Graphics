# Installation and operations

## 1. Requirements

| Requirement | Version / detail |
|---|---|
| Python | 3.12.x for the configured ROCm 6.3 PyTorch wheels |
| Node.js | 24 or newer, only for Node validator/tests |
| LLM provider | Ollama, OpenAI, Anthropic, Gemini, or OpenRouter |
| Browser | Modern browser with JavaScript enabled |
| Optional local CV/OCR | Install the vision extra |

Python dependencies are declared in pyproject.toml. The base application installs NiceGUI, LiteLLM, python-dotenv, defusedxml, and Pillow. The vision extra installs RapidOCR, ONNX Runtime, and headless OpenCV.

## 2. Clone and install

~~~bash
git clone https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics.git
cd AI_Assisted_Tactile_Graphics
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
uv sync --extra vision --extra rocm
cp .env.template .env
~~~

If you only need the UI and do not want local OCR/OpenCV, install the base project with pip install -e . instead. Without the vision extra, Pillow baseline analysis remains available, while OCR and OpenCV report unavailable/not installed.

For development and tests:

~~~bash
uv sync --extra dev --extra vision --extra rocm
~~~

For optional local Florence-2 semantic region analysis:

~~~bash
uv sync --extra vision --extra rocm --extra semantic
~~~

For CPU-only inference, use `uv sync --extra vision --extra cpu --extra semantic` instead. Do not install generic PyPI PyTorch wheels for AMD GPU use. The first explicit semantic-analysis run downloads the Florence-2 model and its Transformers implementation from Hugging Face. Transformers loads the model repository's custom code with `trust_remote_code=True`; this is a local code-execution trust boundary. Semantic inference itself runs locally and does not send the image to the configured LLM provider. The optional SlimSAM route is separately installed with `uv sync --extra vision --extra rocm --extra slimsam` (add `--extra semantic` only if Florence-2 is also needed); it is loaded only when the user selects **Run SlimSAM Conversion**. See [Semantic diagram understanding](semantic-understanding.md) and [SlimSAM conversion](slimsam.md).

For the documentation toolchain:

~~~bash
uv sync --extra docs
~~~

## 3. AMD ROCm and CPU-only model runtimes

The `rocm` extra selects the PyTorch ROCm 6.3 wheel index and ROCm Triton package on Linux. It is mutually exclusive with the `cpu` extra. Use Python 3.12.x for this wheel set. Install local model dependencies together with the selected backend, for example `uv sync --extra vision --extra rocm --extra semantic --extra slimsam`.

For CPU-only inference, replace `--extra rocm` with `--extra cpu`. The application detects ROCm through `torch.version.hip`; ROCm uses PyTorch's legacy `torch.cuda` namespace and `cuda` device string, but NVIDIA CUDA builds are never selected. ROCm also requires a compatible AMD GPU, Linux host, and matching AMD driver/runtime; the Python wheel does not install the host driver stack.

After installing the ROCm extra, verify that the installed PyTorch build is actually ROCm-enabled:

~~~bash
uv run python -c 'import torch; print("HIP runtime:", torch.version.hip); print("AMD GPU available:", torch.cuda.is_available())'
~~~

`torch.version.hip` should report the ROCm runtime version and GPU availability should be `True`. PyTorch retains the `torch.cuda` API name for ROCm; the HIP version is what distinguishes this AMD build from NVIDIA CUDA.

## 4. Configure the environment

Edit .env. Example for local Ollama:

~~~dotenv
LLM_PROVIDER=ollama
LLM_MODEL=ollama_chat/llama3.2-vision
OLLAMA_API_BASE=http://localhost:11434
HOST=127.0.0.1
PORT=7572
LLM_SUPPORTS_VISION=true
~~~

For OpenAI, Anthropic, Gemini, or OpenRouter, set LLM_PROVIDER, LLM_MODEL, and the matching API key. See [Provider configuration](providers.md).

Do not commit .env. The application loads it through python-dotenv. Environment variables supplied by the process environment may also be used.

## 5. Start the application

~~~bash
uv run tactile-diagram-generator
~~~

Open http://127.0.0.1:7572. HOST and PORT can be changed through environment variables. The default bind address is localhost. The configured provider/model is displayed in the page header.

## 6. First-run OCR setup

The first raster analysis initializes RapidOCR. The model files may be downloaded to the RapidOCR cache on first use, so initial startup can require network access. Later runs reuse the initialized engine in the application process and the cached model files. OCR inference runs locally through ONNX Runtime; the OCR image is not sent to a hosted OCR service.

If the runtime cannot load the package, ONNX Runtime, model files, or inference, the report records the OCR failure and generation may continue using the original figure and other available analysis.

## 7. Build and preview documentation

~~~bash
mkdocs serve
mkdocs build
zensical serve
zensical build
~~~

The repository maintains MkDocs and Zensical configurations. GitHub Actions validates the documentation builds; the Zensical site is configured for GitHub Pages deployment from main.

## 8. Troubleshooting

| Symptom | Checks |
|---|---|
| App exits at startup | Verify Python 3.12.x, dependencies, provider setting, and port availability |
| Unsupported provider | LLM_PROVIDER must be ollama, openai, anthropic, gemini, or openrouter |
| Provider authentication error | Check the provider-specific key name and account/model access |
| Ollama connection failure | Confirm Ollama is running and OLLAMA_API_BASE is reachable |
| Model rejects image content | Select a vision-capable model; check LLM_SUPPORTS_VISION |
| OCR says not installed | Run `uv sync --extra vision --extra rocm` (or `--extra cpu` for CPU-only setup) |
| OCR says unavailable | Check ONNX Runtime installation, first-run network/model download, cache permissions, and logs |
| Analysis fails on large image | Source image exceeds the 40 MP analysis safety limit |
| SVG upload rejected | Inspect XML and remove active elements, event handlers, or external references |
| Node tests fail | Use Node.js 24+, then run `npm install` and `npm test` (use `npm ci` after `package-lock.json` is committed) |
| Documentation build fails | Install the docs extra and run the build command for the failing configuration |

## 9. Deployment and privacy

The application has no built-in login, authorization, multi-tenant project store, TLS termination, or durable storage. The default host is 127.0.0.1 for local use. Do not expose the server to the internet or an untrusted LAN without adding authentication, TLS, reverse-proxy hardening, request controls, and operational monitoring.

Hosted providers receive raster source images and the edge-analysis preview. SVG uploads are sent as SVG text. Review the selected provider's retention and privacy terms before using confidential, personal, student, patient, or otherwise sensitive figures. The application does not claim that provider-side data is local or private.

Temporary workspace files are created for each page session. The application does not implement project persistence, session recovery, or an explicit long-term retention policy. Protect the host and its temporary storage accordingly.
