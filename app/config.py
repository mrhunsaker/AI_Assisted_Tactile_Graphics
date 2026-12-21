"""Environment-backed application settings."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODELS = {
    "ollama": "ollama_chat/llama3.2-vision",
    "openai": "gpt-4o",
    "anthropic": "claude-3-7-sonnet-latest",
    "gemini": "gemini/gemini-2.5-flash",
    "openrouter": "openrouter/anthropic/claude-3.7-sonnet",
}


@dataclass(frozen=True)
class Settings:
    provider: str = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    model: str = os.getenv(
        "LLM_MODEL",
        DEFAULT_MODELS.get(os.getenv("LLM_PROVIDER", "ollama").strip().lower(), DEFAULT_MODELS["ollama"]),
    ).strip()
    host: str = os.getenv("HOST", "127.0.0.1").strip()
    port: int = int(os.getenv("PORT", "8080"))

    def validate(self) -> None:
        supported = set(DEFAULT_MODELS)
        if self.provider not in supported:
            raise ValueError(
                f"Unsupported LLM_PROVIDER {self.provider!r}; choose one of {', '.join(sorted(supported))}."
            )
        if not self.model:
            raise ValueError("LLM_MODEL must not be empty.")
        if not 1 <= self.port <= 65535:
            raise ValueError("PORT must be between 1 and 65535.")


settings = Settings()
