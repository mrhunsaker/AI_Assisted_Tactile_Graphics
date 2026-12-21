# Installation

Requires Python 3.14+ and an LLM provider or local Ollama.

```bash
git clone https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics.git
cd AI_Assisted_Tactile_Graphics
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.template .env
```

Configure `.env`; never commit credentials. Run `python -m app.main` and open http://127.0.0.1:8080.

Install docs dependencies with `pip install -e '.[docs]'`. Preview the MkDocs configuration with `mkdocs serve` or the Zensical configuration with `zensical serve`; build with `mkdocs build` or `zensical build` respectively. GitHub Actions validates both builds and deploys the Zensical site from `main`.
