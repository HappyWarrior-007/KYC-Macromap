from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    finlight_api_key: str = ""
    finlight_base_url: str = "https://api.finlight.me"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-5-20250929"
    portfolio_path: Path = ROOT_DIR / "data" / "sample_portfolio.json"
    cors_origins: str = "*"
    finlight_page_size: int = 15
    trigger_candidate_count: int = 5

    @field_validator("portfolio_path", mode="before")
    @classmethod
    def resolve_portfolio_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = ROOT_DIR / path
        return path


def get_settings() -> Settings:
    """Load settings from .env on each call (picks up key changes without full restart)."""
    return Settings()


# Default instance for module-level use at import time
settings = get_settings()


def missing_api_keys() -> list[str]:
    current = get_settings()
    missing: list[str] = []
    if not current.finlight_api_key.strip():
        missing.append("FINLIGHT_API_KEY")
    if not current.anthropic_api_key.strip():
        missing.append("ANTHROPIC_API_KEY")
    return missing
