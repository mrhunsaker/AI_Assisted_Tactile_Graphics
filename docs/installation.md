# Installation

## Requirements

- Python 3.11+
- An LLM provider account or a local Ollama server
- A modern browser

## Setup

```bash
git clone https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics.git
cd AI_Assisted_Tactile_Graphics
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .
cp .env.template .env
```

Edit `.env` with your provider, model, and credentials. Never commit `.env`.

Start the app:

```bash
python -m app.main
```

Open http://127.0.0.1:8080.

## Documentation preview

```bash
pip install -e '.[docs]'
zensical serve
```

Build with `zensical build`. MkDocs-compatible configuration is also supplied in `mkdocs.yml`.
