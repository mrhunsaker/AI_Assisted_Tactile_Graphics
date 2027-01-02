# Privacy and data handling

## FERPA-protected student information

**The application defaults to an enforced local-only LLM mode. With `PRIVACY_MODE=local_only` (the default), the application does not send prompts, source images, OCR text, generated image derivatives, analysis reports, or SVG content to OpenAI, Anthropic, Google Gemini, OpenRouter, or another hosted LLM endpoint. The LLM route is restricted to a loopback Ollama endpoint and rejects Ollama cloud model identifiers. Student FERPA-protected information therefore stays on the computer when this mode is used with a genuinely local Ollama model and a trusted local deployment.**

This is a technical data-routing control, not a legal determination that a particular deployment is FERPA-compliant. The application does not identify or redact student names, IDs, faces, school details, or other personally identifiable information. Local-only mode is important precisely because images and OCR text may contain information that automated detection could miss. Do not switch to provider mode for any source, prompt, project, or output containing student education records or other information that must remain local.

To preserve the local-only boundary:

1. Keep `PRIVACY_MODE=local_only` (the default).
2. Use a locally installed Ollama model, not an Ollama cloud model.
3. Keep `OLLAMA_API_BASE` on `localhost`, `127.0.0.1`, or `::1`; the application rejects non-loopback endpoints in local-only mode.
4. Do not expose the app or Ollama to an untrusted network. The default app bind is `127.0.0.1`; changing `HOST` or deploying behind a proxy changes the browser-to-app trust boundary.
5. Do not upload project archives, source images, screenshots, logs, or exports to third-party services if they contain protected information.
6. Protect the computer, local model cache, temporary workspace, backups, and downloaded `.tactileproj` archives with the institution's required device and access controls.

## Local-only and hosted-provider modes

| Mode / provider | Where the prompt and content go | What leaves the application computer? |
|---|---|---|
| `PRIVACY_MODE=local_only` + local Ollama | Loopback Ollama service on the same computer | No prompt, image, OCR, analysis, or SVG content is sent to a hosted LLM by this application. Ollama/model installation may separately contact model registries to download model weights and metadata; those downloads are not the user's figure or prompt. |
| `PRIVACY_MODE=provider` + OpenAI | OpenAI API endpoint via LiteLLM | Prompt text, bounded source-image derivative or SVG markup, optional edge preview, analysis JSON, and previous SVG on refinement. |
| `PRIVACY_MODE=provider` + Anthropic / Claude | Anthropic API endpoint via LiteLLM | Same payload categories; processed under Anthropic's API terms and settings. |
| `PRIVACY_MODE=provider` + Google Gemini | Gemini API endpoint via LiteLLM | Same payload categories; processed under Google's applicable API terms and settings. |
| `PRIVACY_MODE=provider` + OpenRouter | OpenRouter API, which may route to the selected downstream model provider(s) | Same payload categories; OpenRouter and the selected downstream provider may process or retain request data under their respective terms and routing settings. |

`PRIVACY_MODE=provider` is an explicit opt-in that disables the local-only egress restriction. The application does not redact student information in provider mode. Only use it with content approved for external processing. Provider account settings, data-retention terms, regional routing, training policies, and contractual protections are controlled by the provider, not this repository.

OpenAI API use is not the same as using the consumer ChatGPT website or app. Claude API use is not the same as using Claude.ai. This application uses LiteLLM API integrations; it does not sign into a user's ChatGPT or Claude consumer account. API retention and privacy terms may differ from consumer-product terms. Confirm current terms with the selected provider before enabling provider mode.

## Exact content assembled for LLM requests

The LLM route is user-triggered for generation or refinement. Upload and local analysis do not by themselves submit a prompt to the configured LLM. The following content can be included when generation/refinement is started:

- **Text prompt:** original filename; user instructions; page dimensions, margins, device profile, Braille geometry and production constraints; machine-readable tactile guidance; and local analysis JSON.
- **Local analysis JSON:** image statistics and geometric findings; OCR candidate text and coordinates; accepted/reviewed labels; and, if explicitly run, unverified Florence-2 descriptions and approximate boxes. Accepted UEB translations may be present in the report.
- **Raster image:** an EXIF-corrected RGB JPEG derivative of the source image, resized to a maximum 2,048-pixel longest side and 4 MB. The original upload is not modified.
- **Optional edge preview:** a second bounded JPEG derivative of the local edge-analysis preview.
- **SVG input:** SVG markup is sent as text rather than a raster image.
- **Refinement:** the previous generated SVG is added to the text content along with the new instructions.
- **Response:** generated SVG text streams back to the application computer and is checked locally by the SVG safety gate and structural validator.

The prompt-inspection UI displays assembled text, not image bytes. A generated SVG is not sent to the provider unless it is later included in a refinement request.

## Data-flow diagram

```mermaid
flowchart TD
    A["Browser upload / user instructions"] --> B["Application host: temporary session workspace"]
    B --> C["Local Pillow / OpenCV / RapidOCR"]
    C --> D["Local OCR labels, geometry and analysis JSON"]
    D --> E{"Optional local Florence-2?"}
    E -->|"Explicitly run"| F["Local captions and approximate boxes"]
    E -->|"Skip"| G["Reviewed local context"]
    F --> G
    B --> H["Source image / SVG"]
    G --> I{"PRIVACY_MODE"}
    H --> I
    I -->|"local_only (default)"| J["Loopback Ollama only; local model"]
    J --> K["SVG response returns to local app"]
    I -->|"provider (explicit opt-in)"| L["Assemble prompt + analysis JSON + source derivative / SVG + optional edge preview + previous SVG"]
    L --> M{"Configured provider"}
    M --> N["OpenAI API"]
    M --> O["Anthropic Claude API"]
    M --> P["Google Gemini API"]
    M --> Q["OpenRouter API and selected downstream model"]
    N --> R["Hosted model response"]
    O --> R
    P --> R
    Q --> R
    R --> K
    K --> S["Local SVG safety + structural validation"]
    S --> T["Local preview, project archive and export"]
    C -.-> U["OCR / image content remains local"]
    F -.-> U
    T -.-> V["Saved only where user chooses: local disk / downloaded archive"]
```

## What is collected, retained, and not collected

| Data category | Local application behavior | Shared externally by default? |
|---|---|---|
| Source image, multipage documents and SVG | Stored in a temporary per-browser-page workspace while the session is active. | No. |
| OCR text, boxes, edge data and analysis reports | Computed and held locally; may be included in an LLM request only in provider mode. | No. |
| Florence-2 and SlimSAM inputs/results | Explicit local inference; model weights may be downloaded from Hugging Face on first use. | No figure or prompt content is sent by these local inference routes. |
| User prompts and generation instructions | Held in the local session and prompt preview; sent only when the LLM generation/refinement action is invoked. | No in local-only mode; yes in provider mode. |
| Generated SVG and validation reports | Returned to and validated on the local application host. | Not sent on initial generation; a previous SVG is included if user invokes refinement in provider mode. |
| Project archive and revision history | Created as a user-initiated downloadable local file; not automatically uploaded to a server-side project store. | No, unless the user manually shares it or a deployment adds such a service. |
| API keys | Read from local environment / `.env` by LiteLLM. | Used to authenticate provider API requests; they are not intentionally included in prompt content. |
| Usage analytics / advertising identifiers / gaze telemetry | This repository does not implement analytics, advertising trackers, user accounts, or eye-gaze tracking. | No application-level gaze or analytics stream is implemented. |

The application has no database, cloud project repository, account system, or background prompt-upload queue. Temporary session files are removed on browser disconnect after active processing stops. User-downloaded project archives, backups, model caches, and operating-system backups persist according to the user's storage policy.

Model downloads are distinct from inference data. On first use, optional Florence-2/SlimSAM and OCR components may download code or model weights from their configured upstream repositories. The downloaded artifacts are model/software assets; the application's source image, OCR labels, prompts, and generated SVG are not uploaded as part of those downloads. Review upstream model code and licensing before enabling it.

## Provider-mode decision checklist

Before setting `PRIVACY_MODE=provider`, confirm that:

- the source image and any embedded labels contain no student education records or other restricted personal information;
- OCR output, user instructions, local analysis, previous SVGs, and all other prompt context are also approved for external processing;
- the provider, model, region, retention policy, training policy, and contractual terms are acceptable to the institution;
- the person operating the application has authority to submit the content;
- no provider-side routing (including OpenRouter downstream selection) violates institutional policy.

## Scope and limitations

Local-only mode is an application-level routing control. It does not secure a compromised computer, prevent a user from copying data, protect files from other local accounts, control operating-system telemetry, or replace institutional device/network controls. It cannot establish that a particular data item is or is not FERPA-protected. Institutions remain responsible for policy, contracts, access controls, retention, and legal review.

Do not describe provider mode as FERPA-safe based solely on a provider's marketing statements. If a hosted service is approved for a specific education-record use case, that approval and the required contractual controls must be established by the institution independently.
