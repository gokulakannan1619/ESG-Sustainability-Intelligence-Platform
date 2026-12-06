from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env")


@dataclass(frozen=True)
class AppSettings:
    """Typed local configuration loaded from environment variables."""

    app_name: str = os.getenv("APP_NAME", "ESG Intelligence AI")
    env: str = os.getenv("FLASK_ENV", "development")
    debug: bool = os.getenv("FLASK_DEBUG", "1") == "1"
    host: str = os.getenv("BACKEND_HOST", "127.0.0.1")
    port: int = int(os.getenv("BACKEND_PORT", "5000"))

    secret_key: str = os.getenv("SECRET_KEY", "local-dev-secret-key-change-in-env-32chars")
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "local-jwt-secret-key-change-in-env-32chars")
    jwt_access_expires_minutes: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "60"))

    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5173")

    sqlalchemy_database_uri: str = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:password@127.0.0.1:3306/esg_intelligence_db",
    )

    upload_dir: str = os.getenv("UPLOAD_DIR", str(PROJECT_ROOT / "storage" / "uploads"))
    processed_dir: str = os.getenv("PROCESSED_DIR", str(PROJECT_ROOT / "storage" / "processed"))
    reports_dir: str = os.getenv("REPORTS_DIR", str(PROJECT_ROOT / "storage" / "reports"))
    chroma_persist_dir: str = os.getenv(
        "CHROMA_PERSIST_DIR", str(PROJECT_ROOT / "vector_store" / "chroma")
    )
    max_content_length_bytes: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50")) * 1024 * 1024


def load_flask_config(overrides: dict[str, object] | None = None) -> dict[str, object]:
    """Build Flask app.config dictionary from AppSettings and optional test overrides."""
    s = AppSettings()
    config: dict[str, object] = {
        "APP_NAME": s.app_name,
        "ENV": s.env,
        "DEBUG": s.debug,
        "SECRET_KEY": s.secret_key,
        "JWT_SECRET_KEY": s.jwt_secret_key,
        "JWT_ACCESS_EXPIRES_MINUTES": s.jwt_access_expires_minutes,
        "CORS_ORIGINS": [origin.strip() for origin in s.cors_origins.split(",") if origin.strip()],
        "SQLALCHEMY_DATABASE_URI": s.sqlalchemy_database_uri,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        "UPLOAD_DIR": s.upload_dir,
        "PROCESSED_DIR": s.processed_dir,
        "REPORTS_DIR": s.reports_dir,
        "CHROMA_PERSIST_DIR": s.chroma_persist_dir,
        "MAX_CONTENT_LENGTH": s.max_content_length_bytes,
    }
    if overrides:
        config.update(overrides)
    return config
