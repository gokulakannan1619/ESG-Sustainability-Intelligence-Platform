from __future__ import annotations

import io
from pathlib import Path

import bcrypt
import pytest
from cryptography.fernet import Fernet
from werkzeug.datastructures import FileStorage

from app import create_app
from app.exceptions.handlers import AppError
from app.extensions import db
from app.models.identity import Company
from app.services.auth_service import hash_password, verify_password
from app.services.document_service import store_document_upload
from app.services.file_encryption import read_document


def _security_app(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "PROCESSED_DIR": str(tmp_path / "processed"),
            "REPORTS_DIR": str(tmp_path / "reports"),
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
            "DOCUMENT_ENCRYPTION_KEY": Fernet.generate_key().decode("ascii"),
        }
    )
    with app.app_context():
        db.create_all()
        db.session.add(
            Company(
                name="Secure Uploads Ltd.",
                industry="Manufacturing",
                location="Chennai",
                reporting_period="FY 2025",
                frameworks_json=[],
            )
        )
        db.session.commit()
    return app


def test_password_hash_supports_long_passwords_and_legacy_bcrypt():
    long_password = "A" * 100
    hashed = hash_password(long_password)
    assert verify_password(long_password, hashed)
    assert not verify_password(long_password + "!", hashed)
    legacy_hash = bcrypt.hashpw(b"LegacyPassword123!", bcrypt.gensalt()).decode("utf-8")
    assert verify_password("LegacyPassword123!", legacy_hash)


def test_upload_requires_matching_file_signature_and_encrypts_storage(tmp_path: Path):
    app = _security_app(tmp_path)
    with app.app_context():
        company = db.session.query(Company).one()
        pdf_data = b"%PDF-1.7\nminimal fixture"
        document = store_document_upload(
            FileStorage(stream=io.BytesIO(pdf_data), filename="report.pdf"),
            company.id,
            2025,
        )
        encrypted_path = Path(document.storage_path)
        assert encrypted_path.read_bytes().startswith(b"gAAAA")
        assert read_document(encrypted_path) == pdf_data

        with pytest.raises(AppError, match="content does not match"):
            store_document_upload(
                FileStorage(stream=io.BytesIO(b"MZ executable"), filename="spoofed.pdf"),
                company.id,
                2025,
            )


def test_cli_creates_only_the_initial_administrator(tmp_path: Path):
    app = _security_app(tmp_path)
    result = app.test_cli_runner().invoke(
        args=[
            "create-admin",
            "--full-name",
            "Bootstrap Admin",
            "--email",
            "admin@esg.local",
        ],
        input="StrongPassword123!\nStrongPassword123!\n",
    )
    assert result.exit_code == 0, result.output
    assert "Initial administrator created" in result.output

    second_attempt = app.test_cli_runner().invoke(
        args=[
            "create-admin",
            "--full-name",
            "Second Admin",
            "--email",
            "second-admin@esg.local",
        ],
        input="StrongPassword123!\nStrongPassword123!\n",
    )
    assert second_attempt.exit_code != 0
    assert "only available before user registration" in second_attempt.output


def test_login_rate_limit_and_https_response_headers(tmp_path: Path):
    app = create_app(
        {
            "TESTING": False,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "PROCESSED_DIR": str(tmp_path / "processed"),
            "REPORTS_DIR": str(tmp_path / "reports"),
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
            "RATELIMIT_ENABLED": True,
            "RATELIMIT_STORAGE_URI": "memory://",
        }
    )
    with app.app_context():
        db.create_all()
    client = app.test_client()
    csrf_token = client.get("/api/v1/auth/csrf").get_json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf_token}

    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@esg.local", "password": "WrongPassword123!"},
            headers=headers,
        )
        assert response.status_code == 401
    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@esg.local", "password": "WrongPassword123!"},
        headers=headers,
    )
    assert limited.status_code == 429
    assert limited.get_json()["error"] == "too_many_requests"
    app.config["FORCE_HTTPS"] = True
    secure_response = client.get("/api/v1/health")
    assert secure_response.status_code == 308
    assert secure_response.headers["Location"].startswith("https://")
    assert secure_response.headers["X-Content-Type-Options"] == "nosniff"


def test_signed_csrf_allows_allowed_cross_origin_without_cookies_and_rejects_forged(tmp_path: Path):
    app = _security_app(tmp_path)
    app.config["CORS_ORIGINS"] = ["https://esg-intelligence-web-uvwo.onrender.com"]
    token_client = app.test_client()
    csrf_token = token_client.get("/api/v1/auth/csrf").get_json()["csrf_token"]

    cookieless_client = app.test_client()
    allowed_resp = cookieless_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@esg.local", "password": "WrongPassword123!"},
        headers={
            "Origin": "https://esg-intelligence-web-uvwo.onrender.com",
            "X-CSRF-Token": csrf_token,
        },
    )
    assert allowed_resp.status_code == 401

    forged_resp = cookieless_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@esg.local", "password": "WrongPassword123!"},
        headers={
            "Origin": "https://esg-intelligence-web-uvwo.onrender.com",
            "X-CSRF-Token": "forged.token",
        },
    )
    assert forged_resp.status_code == 403

    bad_origin_resp = cookieless_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@esg.local", "password": "WrongPassword123!"},
        headers={
            "Origin": "https://evil.example.com",
            "X-CSRF-Token": csrf_token,
        },
    )
    assert bad_origin_resp.status_code == 403
