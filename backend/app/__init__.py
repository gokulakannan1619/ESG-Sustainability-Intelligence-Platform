from __future__ import annotations

import importlib
from pathlib import Path

import click
from cryptography.fernet import Fernet
from flask import Flask, abort, redirect, request, send_from_directory
from flask.cli import with_appcontext
from werkzeug.middleware.proxy_fix import ProxyFix

from app.api.auth import auth_bp
from app.api.calculations import calculations_bp
from app.api.companies import companies_bp
from app.api.compliance_conflicts import compliance_conflicts_bp
from app.api.datasets import datasets_bp
from app.api.documents import documents_bp
from app.api.evidence import evidence_bp
from app.api.health import health_bp
from app.api.operations import operations_bp
from app.api.quality import quality_bp
from app.api.questionnaires import questionnaires_bp
from app.api.web_research import web_research_bp
from app.config.settings import load_flask_config
from app.exceptions.handlers import register_exception_handlers
from app.extensions import cors, db, limiter, migrate
from app.services.auth_service import validate_csrf_token
from app.utils.logging_config import configure_logging


def create_app(config_overrides: dict[str, object] | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    configure_logging()
    app = Flask(__name__)
    app.config.update(load_flask_config(config_overrides))
    if app.testing:
        app.config["RATELIMIT_ENABLED"] = False
    encryption_key = str(app.config.get("DOCUMENT_ENCRYPTION_KEY", "")).strip()
    if encryption_key:
        Fernet(encryption_key.encode("ascii"))
    cookie_samesite = str(app.config.get("COOKIE_SAMESITE", "Lax")).lower()
    if cookie_samesite not in {"lax", "strict", "none"}:
        raise RuntimeError("COOKIE_SAMESITE must be Lax, Strict, or None")
    if cookie_samesite == "none" and not app.config.get("COOKIE_SECURE"):
        raise RuntimeError("COOKIE_SECURE must be enabled when COOKIE_SAMESITE=None")
    if app.config.get("ENV") == "production":
        for secret_name in ("SECRET_KEY", "JWT_SECRET_KEY"):
            secret = str(app.config.get(secret_name, ""))
            if len(secret) < 32 or "replace-with" in secret or "change-in-env" in secret:
                raise RuntimeError(f"{secret_name} must be a strong, unique production secret")
        if str(app.config.get("RATELIMIT_STORAGE_URI", "memory://")).startswith("memory://"):
            raise RuntimeError(
                "Production rate limiting requires a shared storage backend such as Redis"
            )
        if not app.config.get("COOKIE_SECURE") or not app.config.get("FORCE_HTTPS"):
            raise RuntimeError("Production requires secure cookies and HTTPS enforcement")
        if not encryption_key:
            raise RuntimeError("Production requires DOCUMENT_ENCRYPTION_KEY for uploaded documents")
        database_uri = str(app.config.get("SQLALCHEMY_DATABASE_URI", ""))
        is_mysql = database_uri.startswith("mysql")
        is_postgres = database_uri.startswith("postgresql")
        if "root:password@" in database_uri or not (is_mysql or is_postgres):
            raise RuntimeError("Production requires a configured MySQL or PostgreSQL DATABASE_URL")
        if is_mysql and not app.config.get("MYSQL_SSL_CA"):
            raise RuntimeError("Production requires MYSQL_SSL_CA for encrypted MySQL connections")
    trusted_proxy_hops = int(app.config.get("TRUSTED_PROXY_HOPS", 0))
    if trusted_proxy_hops > 0:
        app.wsgi_app = ProxyFix(  # type: ignore[method-assign]
            app.wsgi_app,
            x_for=trusted_proxy_hops,
            x_proto=trusted_proxy_hops,
            x_host=trusted_proxy_hops,
        )

    for key in ("UPLOAD_DIR", "PROCESSED_DIR", "REPORTS_DIR", "CHROMA_PERSIST_DIR"):
        path_val = app.config.get(key)
        if isinstance(path_val, str) and path_val:
            Path(path_val).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    cors.init_app(
        app,
        supports_credentials=True,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", [])}},
    )

    importlib.import_module("app.models")

    for bp in (
        health_bp,
        auth_bp,
        companies_bp,
        datasets_bp,
        documents_bp,
        evidence_bp,
        questionnaires_bp,
        calculations_bp,
        compliance_conflicts_bp,
        operations_bp,
        quality_bp,
        web_research_bp,
    ):
        app.register_blueprint(bp)

    register_exception_handlers(app)

    @app.cli.command("create-admin")
    @click.option("--full-name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option(confirmation_prompt=True)
    @with_appcontext
    def create_admin_command(full_name: str, email: str, password: str) -> None:
        from app.exceptions.handlers import AppError
        from app.services.auth_service import create_initial_admin

        try:
            user = create_initial_admin(full_name, email, password)
        except AppError as exc:
            raise click.ClickException(exc.message) from exc
        click.echo(f"Initial administrator created for {user.email}")

    @app.cli.command("seed-indian-companies")
    @with_appcontext
    def seed_indian_companies_command() -> None:
        from flask import current_app

        from app.models.document import ExtractedMetric
        from app.services.seed_service import process_indian_companies, seed_indian_companies

        summary = seed_indian_companies()
        if db.session.query(ExtractedMetric.id).first() is None:
            proc = process_indian_companies(str(current_app.config["DATASET_DIR"]))
            click.echo(
                f"Seeded {summary['companies_added']} Indian companies and processed "
                f"{proc['companies_processed']} companies."
            )
            return
        click.echo(
            f"Seeded {summary['companies_added']} Indian companies and "
            f"{summary['facilities_added']} facilities."
        )

    @app.cli.command("process-indian-companies")
    @with_appcontext
    def process_indian_companies_command() -> None:
        from flask import current_app

        from app.services.seed_service import process_indian_companies

        summary = process_indian_companies(str(current_app.config["DATASET_DIR"]))
        click.echo(
            f"Processed {summary['companies_processed']} Indian companies "
            f"(seeded {summary['companies_seeded']} new companies, "
            f"{summary['facilities_seeded']} new facilities)."
        )

    @app.before_request
    def enforce_request_security():
        if app.config.get("FORCE_HTTPS") and not request.is_secure:
            secure_url = request.url.replace("http://", "https://", 1)
            return redirect(secure_url, code=308)
        if (
            request.path.startswith("/api/v1/")
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and not request.headers.get("Authorization", "").startswith("Bearer ")
        ):
            validate_csrf_token()
        return None

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.path.startswith("/api/"):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            )
        if app.config.get("FORCE_HTTPS"):
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    static_spa = Path(__file__).resolve().parent / "static_spa"
    frontend_dist = (
        static_spa
        if (static_spa / "index.html").is_file()
        else Path(__file__).resolve().parents[2] / "frontend" / "dist"
    )
    if (frontend_dist / "index.html").is_file():

        @app.get("/")
        @app.get("/<path:asset_path>")
        def serve_frontend_spa(asset_path: str = ""):
            if asset_path.startswith("api/") or asset_path == "api":
                abort(404)
            candidate = (frontend_dist / asset_path).resolve()
            if asset_path and candidate.is_file() and frontend_dist.resolve() in candidate.parents:
                return send_from_directory(frontend_dist, asset_path)
            return send_from_directory(frontend_dist, "index.html")

    return app
