from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from app.exceptions.handlers import AppError
from app.services.auth_service import require_auth
from app.services.dataset_service import get_dataset_rows, list_datasets

datasets_bp = Blueprint("datasets", __name__, url_prefix="/api/v1")


def _positive_int(name: str, default: int, maximum: int) -> int:
    raw_value = request.args.get(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise AppError(f"'{name}' must be an integer", status_code=400) from exc
    if value < 1 or value > maximum:
        raise AppError(f"'{name}' must be between 1 and {maximum}", status_code=400)
    return value


@datasets_bp.get("/datasets")
@require_auth()
def get_datasets():
    return jsonify(list_datasets(str(current_app.config["DATASET_DIR"]))), 200


@datasets_bp.get("/datasets/<path:dataset_id>/rows")
@require_auth()
def get_rows(dataset_id: str):
    page = _positive_int("page", 1, 1_000_000)
    page_size = _positive_int("page_size", 50, 100)
    search = request.args.get("search", "").strip()
    if len(search) > 200:
        raise AppError("'search' cannot exceed 200 characters", status_code=400)
    result = get_dataset_rows(
        str(current_app.config["DATASET_DIR"]),
        dataset_id,
        page,
        page_size,
        search,
    )
    return jsonify(result), 200
