from __future__ import annotations

import logging
from typing import Any

from flask import Flask, jsonify
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application exception with safe client-facing error message."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "bad_request",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message=message, status_code=404, error_code="not_found")


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(message=message, status_code=401, error_code="unauthorized")


class ForbiddenError(AppError):
    def __init__(self, message: str = "Insufficient permissions") -> None:
        super().__init__(message=message, status_code=403, error_code="forbidden")


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict") -> None:
        super().__init__(message=message, status_code=409, error_code="conflict")


def register_exception_handlers(app: Flask) -> None:
    """Register centralized safe JSON exception handlers on the Flask application."""

    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        return (
            jsonify(
                {
                    "error": err.error_code,
                    "message": err.message,
                    "details": err.details,
                }
            ),
            err.status_code,
        )

    @app.errorhandler(ValidationError)
    def handle_pydantic_error(err: ValidationError):
        return (
            jsonify(
                {
                    "error": "validation_error",
                    "message": "Input validation failed",
                    "details": err.errors(include_url=False),
                }
            ),
            422,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        return (
            jsonify(
                {
                    "error": err.name.lower().replace(" ", "_"),
                    "message": err.description or err.name,
                }
            ),
            err.code or 500,
        )

    @app.errorhandler(SQLAlchemyError)
    def handle_db_error(err: SQLAlchemyError):
        logger.exception("Database operation failed: %s", type(err).__name__)
        return (
            jsonify(
                {
                    "error": "database_error",
                    "message": "A database error occurred while processing the request.",
                }
            ),
            500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        logger.exception("Unhandled server exception: %s", type(err).__name__)
        return (
            jsonify(
                {
                    "error": "internal_server_error",
                    "message": "An unexpected internal error occurred.",
                }
            ),
            500,
        )
