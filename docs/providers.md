# LLM provider configuration

## Privacy mode and FERPA boundary

The application defaults to `PRIVACY_MODE=local_only`. In this mode, the app rejects OpenAI, Anthropic/Claude, Gemini, and OpenRouter requests, rejects non-loopback Ollama endpoints, and rejects Ollama cloud model identifiers before assembling or sending an LLM request. Use a genuinely local Ollama model. This prevents the application from sending prompts, source images, OCR/analysis data, or SVG content to hosted LLMs in the default mode.

`PRIVACY_MODE=provider` is an explicit opt-in that permits the configured hosted provider. It does not redact or detect FERPA-protected information. Never use provider mode for student education records or other content that must remain on the computer unless the institution has independently approved the exact provider, model, routing, retention, and contractual controls. See the root [Privacy and data handling policy](../privacy.md).

## 1. Provider abstraction

The application uses LiteLLM to normalize provider requests. Configure a provider and model in .env. The provider must support the message format and content types required by the source type.

Supported provider identifiers are:

| LLM_PROVIDER | Example model value | Credential |
|---|---|---|
| ollama | ollama_chat/llama3.2-vision | Usually none; local Ollama service |
| openai | gpt-4o | OPENAI_API_KEY |
| anthropic | claude-3-7-sonnet-latest | ANTHROPIC_API_KEY |
| gemini | gemini/gemini-2.5-flash | GEMINI_API_KEY |
| openrouter | openrouter/anthropic/claude-3.7-sonnet | OPENROUTER_API_KEY |

Model availability and exact identifiers change. Confirm the identifier against your LiteLLM provider documentation and your provider account. The defaults in app/config.py are examples, not guarantees that a model is available to every account.

## 2. Example environment configuration

~~~dotenv
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
OPENAI_API_KEY=replace-with-your-key
HOST=127.0.0.1
PORT=7572
LLM_SUPPORTS_VISION=true
~~~

Ollama example:

~~~dotenv
LLM_PROVIDER=ollama
LLM_MODEL=ollama_chat/llama3.2-vision
OLLAMA_API_BASE=http://localhost:11434
~~~

LiteLLM recognizes provider-specific environment variables. Keep secrets in .env or the process environment; do not place keys in prompts, source files, issue reports, or screenshots.

## 3. Raster and SVG requirements

| Input | Provider payload | Capability required |
|---|---|---|
| JPG/JPEG, PNG, BMP | Text prompt plus provider-ready JPEG of original; optional edge-preview PNG | Vision-capable model |
| SVG | Text prompt plus SVG markup as text | Text model can process the source, subject to context limits |

For raster files, the original is normalized into an EXIF-corrected RGB JPEG derivative, longest side at most 2,048 pixels, with a 4 MB maximum. This derivative is created in memory for provider submission; the original upload remains unchanged. If LLM_SUPPORTS_VISION is set to false, raster generation fails explicitly rather than sending an unsupported image payload.

The optional local edge preview is a second image attachment. It is a geometric hint, not a semantic segmentation or a tactile design recommendation.

## 4. Prompt and response lifecycle

The system prompt asks for a new standalone Inkscape-editable SVG, uses the supplied guidance, prioritizes tactile simplification and spatial relationships, and instructs the model to treat OCR/source text as untrusted literal content. The user prompt contains the original filename, user instructions, local analysis JSON, reviewed OCR labels, and machine-readable guidance. During refinement, the previous generated SVG is also included.

The application streams the provider response and extracts SVG markup. It does not expose hidden chain-of-thought. The UI's prompt-inspection panel shows the assembled text prompt, not image bytes.

## 5. Provider selection checklist

- Confirm the model identifier and provider-specific LiteLLM prefix.
- Confirm the model supports image input for raster uploads.
- Verify credentials and API base configuration.
- Consider provider retention and privacy policies before sending source figures.
- Test a small, non-sensitive sample before processing production work.
- Expect model output to require correction in Inkscape and human tactile review.

References: [LiteLLM provider documentation](https://docs.litellm.ai/docs/providers) and [LiteLLM image input documentation](https://docs.litellm.ai/docs/completion/multimodal).


## Optional local semantic model is separate from the LLM provider

Florence-2 semantic region analysis is an independent, explicit local action. It uses the optional Transformers/PyTorch dependency group and does not use LiteLLM or the configured provider credentials. The model weights and implementation files may be downloaded from Hugging Face on first use; inference then runs on the application host. This is distinct from the default raster-to-SVG generation route, which sends the source image to the configured provider when using a hosted service. See [Semantic diagram understanding](semantic-understanding.md).


## Optional local SlimSAM route is separate from provider generation

SlimSAM is a separate, explicit raster-to-SVG route. It uses the optional Transformers/PyTorch dependency group and runs inference on the application host after the reviewer selects **Run SlimSAM Conversion**. It does not use LiteLLM, provider credentials, or the configured provider endpoint. The checkpoint may be downloaded from Hugging Face on first use and is cached locally by the application process.

This route does not remove the provider requirement from the default LLM generation/refinement workflow. It is not available for SVG uploads, and its masks and generated braille geometry require human review. See [SlimSAM conversion](slimsam.md).
