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
    def validate(self):
        if self.provider not in {"ollama","openai","anthropic","gemini","openrouter"}: raise ValueError("Unsupported LLM_PROVIDER")
settings=Settings()
