"""Application configuration settings."""

import json
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "AI Spirometry Reporter"
    app_version: str = "1.0.0"
    debug: bool = False

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Database - SQLite by default for standalone use
    database_url: str = "sqlite+aiosqlite:///data/spirometry.db"
    database_echo: bool = False  # Set to True to log SQL queries

    # Security
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # OpenAI API (can be configured via web interface)
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"

    # Medical Guidelines
    gli_version: str = "GLI-2012"
    guidelines_version: str = "ATS/ERS 2022"

    # Processing
    max_report_latency_seconds: int = 30
    max_upload_size_mb: int = 10

    # RAG (ChromaDB)
    chroma_persist_dir: str = "data/chroma"
    chroma_collection: str = "spirometry_approved_reports"
    rag_enabled: bool = True
    rag_max_examples: int = 3

    # User settings file (for web-based configuration)
    user_settings_file: str = "data/user_settings.json"


# Global settings instance
settings = Settings()


# Runtime settings that can be modified via web interface
class RuntimeSettings:
    """Runtime settings that can be modified without restarting the server."""

    _instance = None
    _settings_file = Path(settings.user_settings_file)

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load()
        return cls._instance

    def _load(self):
        """Load settings from file."""
        self._data = {
            "openai_api_key": None,
            "openai_model": "gpt-4o-mini",
            "institution_name": "",
            "physician_name": "",
            "physician_crm": "",
        }
        if self._settings_file.exists():
            try:
                with open(self._settings_file, "r") as f:
                    saved = json.load(f)
                    self._data.update(saved)
            except (json.JSONDecodeError, IOError):
                pass

    def _save(self):
        """Save settings to file."""
        self._settings_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self._settings_file, "w") as f:
            json.dump(self._data, f, indent=2)

    @property
    def openai_api_key(self) -> Optional[str]:
        return self._data.get("openai_api_key") or settings.openai_api_key

    @openai_api_key.setter
    def openai_api_key(self, value: str):
        self._data["openai_api_key"] = value
        self._save()

    @property
    def openai_model(self) -> str:
        return self._data.get("openai_model", "gpt-4o-mini")

    @openai_model.setter
    def openai_model(self, value: str):
        self._data["openai_model"] = value
        self._save()

    @property
    def institution_name(self) -> str:
        return self._data.get("institution_name", "")

    @institution_name.setter
    def institution_name(self, value: str):
        self._data["institution_name"] = value
        self._save()

    @property
    def physician_name(self) -> str:
        return self._data.get("physician_name", "")

    @physician_name.setter
    def physician_name(self, value: str):
        self._data["physician_name"] = value
        self._save()

    @property
    def physician_crm(self) -> str:
        return self._data.get("physician_crm", "")

    @physician_crm.setter
    def physician_crm(self, value: str):
        self._data["physician_crm"] = value
        self._save()

    def to_dict(self) -> dict:
        """Return settings as dict (without sensitive data)."""
        return {
            "openai_api_key_configured": bool(self.openai_api_key),
            "openai_model": self.openai_model,
            "institution_name": self.institution_name,
            "physician_name": self.physician_name,
            "physician_crm": self.physician_crm,
        }

    def update(self, data: dict):
        """Update multiple settings at once."""
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)


# Singleton instance
runtime_settings = RuntimeSettings()
