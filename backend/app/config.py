from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """12-factor settings. Keys stay in the environment, never in the repo."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_dir: str = "data"
    static_dir: str = ""
    llm_provider: str = "auto"
    llm_model: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    openrouter_api_key: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"
    max_upload_bytes: int = 5_000_000

    def resolved_data_dir(self) -> Path:
        path = Path(self.data_dir)
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path

    def resolved_static_dir(self) -> Path | None:
        raw = self.static_dir.strip()
        path = Path(raw) if raw else BACKEND_ROOT / "static"
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path if path.exists() else None

    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]
