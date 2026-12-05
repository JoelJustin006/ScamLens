"""Application configuration for the ScamLens backend."""

from dataclasses import dataclass
import os
from pathlib import Path
import secrets
from dotenv import load_dotenv

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent.parent / "scamlens_history.db")

SUPPORTED_LLM_PROVIDERS = ("rules", "groq", "ollama")
SUPPORTED_CHANNELS = (
    "auto",
    "email",
    "sms",
    "whatsapp",
    "social",
    "chat",
    "web",
    "website",
    "voice",
    "phone",
    "phone_call",
    "other",
)
MAX_TEXT_LENGTH = 10000


@dataclass(frozen=True)
class AppConfig:
    """Immutable runtime configuration loaded from environment variables."""

    llm_provider: str
    groq_api_key: str
    groq_model: str
    ollama_base_url: str
    ollama_model: str
    frontend_origin: str
    db_path: str = DEFAULT_DB_PATH
    session_secret: str = ""
    session_cookie_secure: bool = False
    session_lifetime_hours: int = 24
    max_text_length: int = MAX_TEXT_LENGTH
    supported_channels: tuple[str, ...] = SUPPORTED_CHANNELS

    @property
    def is_supported_llm_provider(self) -> bool:
        """Return True if the configured LLM provider is supported."""
        return self.llm_provider in SUPPORTED_LLM_PROVIDERS

    @property
    def effective_llm_provider(self) -> str:
        """Return the configured provider if supported, otherwise 'rules'."""
        if self.is_supported_llm_provider:
            return self.llm_provider
        return "rules"

    @property
    def groq_configured(self) -> bool:
        """Return True when a Groq API key is present without exposing it."""
        return bool(self.groq_api_key)


def load_config() -> AppConfig:
    """Load configuration from .env and process environment variables."""
    load_dotenv()

    raw_provider = os.getenv("LLM_PROVIDER", "rules").strip().lower()
    llm_provider = raw_provider if raw_provider else "rules"

    raw_secret = os.getenv("SESSION_SECRET", "").strip()
    session_secret = raw_secret if raw_secret else secrets.token_hex(32)
    cookie_secure = os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower() == "true"
    try:
        lifetime_hours = max(1, int(os.getenv("SESSION_LIFETIME_HOURS", "24").strip() or "24"))
    except ValueError:
        lifetime_hours = 24

    return AppConfig(
        llm_provider=llm_provider,
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "").strip(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip() or "qwen2.5:3b",
        frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:5174").strip(),
        db_path=os.getenv("SCAMLENS_DB_PATH", DEFAULT_DB_PATH).strip() or DEFAULT_DB_PATH,
        session_secret=session_secret,
        session_cookie_secure=cookie_secure,
        session_lifetime_hours=lifetime_hours,
    )
