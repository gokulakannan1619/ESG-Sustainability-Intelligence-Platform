from __future__ import annotations

import importlib
from pathlib import Path

from flask import Flask

from app.api.auth import auth_bp
from app.api.calculations import calculations_bp
from app.api.companies import companies_bp
from app.api.compliance_conflicts import compliance_conflicts_bp
from app.api.documents import documents_bp
from app.api.evidence import evidence_bp
from app.api.health import health_bp
from app.api.operations import operations_bp
from app.api.questionnaires import questionnaires_bp
from app.config.settings import load_flask_config
from app.exceptions.handlers import register_exception_handlers
from app.extensions import cors, db, migrate
from app.utils.logging_config import configure_logging


def create_app(config_overrides: dict[str, object] | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    configure_logging()
    app = Flask(__name__)
    app.config.update(load_flask_config(config_overrides))

    for key in ("UPLOAD_DIR", "PROCESSED_DIR", "REPORTS_DIR", "CHROMA_PERSIST_DIR"):
        path_val = app.config.get(key)
        if isinstance(path_val, str) and path_val:
            Path(path_val).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", [])}})

    importlib.import_module("app.models")

    for bp in (
        health_bp,
        auth_bp,
        companies_bp,
        documents_bp,
        evidence_bp,
        questionnaires_bp,
        calculations_bp,
        compliance_conflicts_bp,
        operations_bp,
    ):
        app.register_blueprint(bp)

    register_exception_handlers(app)
    return app
