# LLM providers

LiteLLM normalizes provider calls. Configure `LLM_PROVIDER` and `LLM_MODEL` in local `.env`.

| Provider | Example model | Credential |
|---|---|---|
| Ollama | `llama3.2-vision` | Usually none |
| OpenAI | `gpt-4.1` | `OPENAI_API_KEY` |
| Anthropic | `claude-sonnet-4-20250514` | `ANTHROPIC_API_KEY` |
| Gemini | `gemini-2.5-flash` | `GEMINI_API_KEY` |
| OpenRouter | `anthropic/claude-sonnet-4` | `OPENROUTER_API_KEY` |

Raster uploads require a vision-capable model. SVG source is passed as text. See [LiteLLM provider documentation](https://docs.litellm.ai/docs/providers).
