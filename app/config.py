"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Runtime settings for the VCPD AI Wanted-Level Simulator."""

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "12"))
    llm_max_retries: int = int(os.getenv("LLM_MAX_RETRIES", "2"))
    app_host: str = os.getenv("APP_HOST", "127.0.0.1").strip()
    app_port: int = int(os.getenv("APP_PORT", "8000"))

    @property
    def active_provider(self) -> str:
        """Return the highest-priority configured LLM provider."""
        if self.gemini_api_key:
            return "gemini"
        if self.groq_api_key:
            return "groq"
        return "Local Tactical AI"


settings = Settings()
