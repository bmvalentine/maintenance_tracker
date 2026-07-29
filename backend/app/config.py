from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> backend/app -> backend -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration, overridable by MT_*-prefixed env vars or backend/.env."""

    model_config = SettingsConfigDict(env_prefix="MT_", env_file=".env", extra="ignore")

    # §10 portability: everything mutable lives under one relocatable directory.
    data_dir: Path = REPO_ROOT / "data"
    database_url: str | None = None
    secret_key: str | None = None

    session_cookie: str = "mt_session"
    session_max_age: int = 60 * 60 * 24 * 14

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # §4.5 due-soon thresholds, fixed in Phase 1.
    due_soon_meter_threshold: int = 500
    due_soon_day_threshold: int = 30

    @computed_field  # type: ignore[prop-decorator]
    @property
    def db_path(self) -> Path:
        return self.data_dir / "maintenance.db"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite+pysqlite:///{self.db_path}"

    def resolved_secret_key(self) -> str:
        """Return the session signing key, generating a persistent one on first run.

        Shipping a default key would silently make every install forgeable, and
        requiring one up front makes first run fail for no good reason. Instead the
        key is generated once into a gitignored file under data_dir.
        """
        if self.secret_key:
            return self.secret_key

        key_file = self.data_dir / ".secret_key"
        if key_file.exists():
            return key_file.read_text(encoding="utf-8").strip()

        self.data_dir.mkdir(parents=True, exist_ok=True)
        key = secrets.token_urlsafe(48)
        key_file.write_text(key, encoding="utf-8")
        key_file.chmod(0o600)
        return key

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
