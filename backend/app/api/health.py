from __future__ import annotations

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from app.extensions import db

health_bp = Blueprint("health", __name__, url_prefix="/api/v1")


@health_bp.get("/health")
def health_check():
    """Verify Flask application and configured database connectivity."""
    db_status = "connected"
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"

    status_code = 200 if db_status == "connected" else 503
    return (
        jsonify(
            {
                "status": "ok" if db_status == "connected" else "degraded",
                "app": current_app.config.get("APP_NAME", "ESG Intelligence AI"),
                "database": db_status,
            }
        ),
        status_code,
    )
