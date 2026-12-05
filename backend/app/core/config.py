"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "TalentFlow ATS & Onboarding"
    app_env: str = "development"
    api_prefix: str = "/api"
    secret_key: str = "change-me-in-production-use-64-char-random-hex"
    access_token_expire_minutes: int = 720

    # Primary MySQL 8.0 connection string
    database_url: str = "mysql+pymysql://talentflow:talentflow_pass@localhost:3306/talentflow"

    # Storage paths (local disk with R2/S3-compatible key layout)
    upload_dir: str = str(Path(__file__).resolve().parents[2] / "uploads")
    public_app_url: str = "http://localhost:5173"

    # Optional SMTP notification configuration
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "talent@ravionics.dev"

    # Demo seeding on startup
    auto_seed_demo: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
