# AI-Assisted Tactile Graphics

[![CI](https://img.shields.io/github/actions/workflow/status/mrhunsaker/AI_Assisted_Tactile_Graphics/ci.yml?label=CI)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://python.org/)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/)
[![License](https://img.shields.io/github/license/mrhunsaker/AI_Assisted_Tactile_Graphics)](LICENSE)
[![Issues](https://img.shields.io/github/issues/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/issues)
[![PRs](https://img.shields.io/github/issues-pr/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/pulls)

Human-reviewed NiceGUI studio for generating and refining accessible tactile-graphics SVGs.

## Features
- JPG/JPEG, BMP, PNG, and SVG uploads with side-by-side previews.
- New SVG generation using BANA/NLS-inspired JSON guidance.
- Iteration using the immutable original, prior SVG, and new user feedback.
- Streamed model output and application progress panel.
- Preliminary SVG structural validation and SVG download.
- Ollama, OpenAI, Anthropic, Gemini, and OpenRouter through LiteLLM.
- Catppuccin Latte-inspired UI and Zensical/MkDocs documentation.

## Quick start
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.template .env
# Set LLM_PROVIDER, LLM_MODEL and provider credentials in .env
python -m app.main
```
Open http://127.0.0.1:8080. Full docs: [docs/index.md](docs/index.md).

## Docs
```bash
pip install -e '.[docs]'
zensical serve
```

## Standards disclaimer
Generation guidance and structural checks do not certify BANA compliance, UEB transcription correctness, tactile readability, or embosser suitability. Expert review and physical test embossing are required.

## Contributing
Issues and pull requests are encouraged. See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Please report bugs, accessibility barriers, ideas, and standards clarifications through GitHub Issues.
