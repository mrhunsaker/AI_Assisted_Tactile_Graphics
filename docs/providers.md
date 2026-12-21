# LLM providers

The application uses LiteLLM to normalize provider calls. Set `LLM_PROVIDER` and `LLM_MODEL` in the ignored local `.env` file.

| Provider | Example model value | Credential |
|---|---|---|
| Ollama | `llama3.2-vision` (normalized to `ollama_chat/...`) | Usually none |
| OpenAI | `gpt-4.1` | `OPENAI_API_KEY` |
| Anthropic | `claude-sonnet-4-20250514` | `ANTHROPIC_API_KEY` |
| Gemini | `gemini-2.5-flash` (normalized to `gemini/...`) | `GEMINI_API_KEY` |
| OpenRouter | `anthropic/claude-sonnet-4` (normalized to `openrouter/...`) | `OPENROUTER_API_KEY` |

Set `OLLAMA_API_BASE` for a remote/local Ollama endpoint. Vision-capable models are required for raster uploads. For SVG inputs the app also passes the SVG source as text.

LiteLLM provider documentation: https://docs.litellm.ai/docs/providers
