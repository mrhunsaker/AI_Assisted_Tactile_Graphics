"""Environment-backed application configuration."""
from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    provider: str = os.getenv("LLM_PROVIDER", "ollama").lower()
    model: str = os.getenv("LLM_MODEL", "ollama_chat/llama3.2-vision")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8080"))

    def validate(self) -> None:
        allowed = {"ollama", "openai", "anthropic", "gemini", "openrouter"}
        if self.provider not in allowed:
            raise ValueError(f"LLM_PROVIDER must be one of: {', '.join(sorted(allowed))}")

settings = Settings()
