from __future__ import annotations

import base64
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env")


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _normalize_fernet_key(raw_key: str) -> str:
    key = raw_key.strip()
    if not key:
        return ""
    try:
        Fernet(key.encode("ascii"))
        return key
    except Exception:
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest).decode("ascii")


@dataclass(frozen=True)
class AppSettings:
    """Typed local configuration loaded from environment variables."""

    app_name: str = os.getenv("APP_NAME", "ESG Intelligence AI")
    env: str = os.getenv("FLASK_ENV", "development")
    debug: bool = os.getenv("FLASK_DEBUG", "1") == "1"
    host: str = os.getenv("BACKEND_HOST", "127.0.0.1")
    port: int = int(os.getenv("BACKEND_PORT", "5001"))

    secret_key: str = os.getenv("SECRET_KEY", "local-dev-secret-key-change-in-env-32chars")
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "local-jwt-secret-key-change-in-env-32chars")
    jwt_access_expires_minutes: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "15"))
    jwt_refresh_expires_days: int = int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "7"))

    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "0") == "1"
    cookie_samesite: str = os.getenv("COOKIE_SAMESITE", "Lax")
    force_https: bool = os.getenv("FORCE_HTTPS", "0") == "1"
    rate_limit_storage_uri: str = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    mysql_ssl_ca: str = os.getenv("MYSQL_SSL_CA", "")
    document_encryption_key: str = _normalize_fernet_key(os.getenv("DOCUMENT_ENCRYPTION_KEY", ""))
    trusted_proxy_hops: int = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))

    sqlalchemy_database_uri: str = _normalize_database_url(
        os.getenv(
            "DATABASE_URL",
            "mysql+pymysql://root:password@127.0.0.1:3306/esg_intelligence_db",
        )
    )

    upload_dir: str = os.getenv("UPLOAD_DIR", str(PROJECT_ROOT / "storage" / "uploads"))
    processed_dir: str = os.getenv("PROCESSED_DIR", str(PROJECT_ROOT / "storage" / "processed"))
    reports_dir: str = os.getenv("REPORTS_DIR", str(PROJECT_ROOT / "storage" / "reports"))
    chroma_persist_dir: str = os.getenv(
        "CHROMA_PERSIST_DIR", str(PROJECT_ROOT / "vector_store" / "chroma")
    )
    dataset_dir: str = os.getenv("DATASET_DIR", str(PROJECT_ROOT / "data"))
    max_content_length_bytes: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50")) * 1024 * 1024
    async_document_processing: bool = (
        os.getenv("DOCUMENT_PROCESSING_ASYNC", "0" if env == "production" else "1") == "1"
    )


def load_flask_config(overrides: dict[str, object] | None = None) -> dict[str, object]:
    """Build Flask app.config dictionary from AppSettings and optional test overrides."""
    s = AppSettings()
    cors_list = [origin.strip() for origin in s.cors_origins.split(",") if origin.strip()]
    if (
        "https://esg-intelligence-web.onrender.com" in cors_list
        and "https://esg-intelligence-web-uvwo.onrender.com" not in cors_list
    ):
        cors_list.append("https://esg-intelligence-web-uvwo.onrender.com")
    config: dict[str, object] = {
        "APP_NAME": s.app_name,
        "ENV": s.env,
        "DEBUG": s.debug and s.env != "production",
        "SECRET_KEY": s.secret_key,
        "JWT_SECRET_KEY": s.jwt_secret_key,
        "JWT_ACCESS_EXPIRES_MINUTES": s.jwt_access_expires_minutes,
        "JWT_REFRESH_EXPIRES_DAYS": s.jwt_refresh_expires_days,
        "COOKIE_SECURE": s.cookie_secure or s.env == "production",
        "COOKIE_SAMESITE": s.cookie_samesite,
        "FORCE_HTTPS": s.force_https or s.env == "production",
        "RATELIMIT_STORAGE_URI": s.rate_limit_storage_uri,
        "RATELIMIT_ENABLED": True,
        "DOCUMENT_ENCRYPTION_KEY": s.document_encryption_key,
        "MYSQL_SSL_CA": s.mysql_ssl_ca,
        "TRUSTED_PROXY_HOPS": s.trusted_proxy_hops,
        "CORS_ORIGINS": cors_list,
        "SQLALCHEMY_DATABASE_URI": s.sqlalchemy_database_uri,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        "UPLOAD_DIR": s.upload_dir,
        "PROCESSED_DIR": s.processed_dir,
        "REPORTS_DIR": s.reports_dir,
        "CHROMA_PERSIST_DIR": s.chroma_persist_dir,
        "DATASET_DIR": s.dataset_dir,
        "MAX_CONTENT_LENGTH": s.max_content_length_bytes,
        "DOCUMENT_PROCESSING_ASYNC": s.async_document_processing,
    }
    if s.mysql_ssl_ca:
        config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "pool_pre_ping": True,
            "connect_args": {"ssl": {"ca": s.mysql_ssl_ca}},
        }
    if overrides:
        config.update(overrides)
    return config
