"""Enforce the application local-only LLM destination policy."""
from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlsplit


def validate_llm_destination(*, privacy_mode: str, provider: str, model: str, ollama_api_base: str | None = None) -> None:
    """Reject hosted LLM destinations when local-only privacy is selected."""
    if privacy_mode not in {"local_only", "provider"}:
        raise ValueError("PRIVACY_MODE must be local_only or provider.")
    if privacy_mode == "provider":
        return
    if provider != "ollama":
        raise PermissionError(
            "PRIVACY_MODE=local_only blocks hosted LLM providers. Use a local Ollama model, or explicitly set PRIVACY_MODE=provider only when submitted content is approved for external processing."
        )
    model_name = model.strip().lower()
    if model_name.endswith(":cloud") or "/cloud/" in model_name:
        raise PermissionError("PRIVACY_MODE=local_only does not allow Ollama cloud models.")
    endpoint = (ollama_api_base or os.getenv("OLLAMA_API_BASE") or "http://localhost:11434").strip()
    parsed = urlsplit(endpoint)
    host = (parsed.hostname or "").lower()
    loopback = host == "localhost"
    if host:
        try:
            loopback = loopback or ipaddress.ip_address(host).is_loopback
        except ValueError:
            pass
    if parsed.scheme not in {"http", "https"} or not loopback or parsed.username or parsed.password:
        raise PermissionError(
            "PRIVACY_MODE=local_only requires OLLAMA_API_BASE to point directly to a loopback address (localhost, 127.0.0.1, or ::1)."
        )
