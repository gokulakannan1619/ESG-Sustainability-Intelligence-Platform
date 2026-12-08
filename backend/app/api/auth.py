from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from app.exceptions.handlers import NotFoundError, UnauthorizedError
from app.extensions import db, limiter
from app.models.identity import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.auth_service import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    REFRESH_COOKIE,
    authenticate_user,
    create_auth_session,
    issue_csrf_token,
    list_users,
    refresh_auth_session,
    register_user,
    require_auth,
    revoke_auth_session,
    serialize_user,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1")


def _set_auth_cookies(response, access_token: str, refresh_token: str):
    secure = bool(current_app.config.get("COOKIE_SECURE", False))
    access_minutes = int(current_app.config["JWT_ACCESS_EXPIRES_MINUTES"])
    refresh_days = int(current_app.config["JWT_REFRESH_EXPIRES_DAYS"])
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=access_minutes * 60,
        httponly=True,
        secure=secure,
        samesite=str(current_app.config.get("COOKIE_SAMESITE", "Lax")),
        path="/api/v1",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=refresh_days * 24 * 60 * 60,
        httponly=True,
        secure=secure,
        samesite=str(current_app.config.get("COOKIE_SAMESITE", "Lax")),
        path="/api/v1/auth",
    )
    return response


def _clear_auth_cookies(response):
    secure = bool(current_app.config.get("COOKIE_SECURE", False))
    samesite = str(current_app.config.get("COOKIE_SAMESITE", "Lax"))
    response.delete_cookie(
        ACCESS_COOKIE, path="/api/v1", secure=secure, httponly=True, samesite=samesite
    )
    response.delete_cookie(
        REFRESH_COOKIE, path="/api/v1/auth", secure=secure, httponly=True, samesite=samesite
    )
    return response


@auth_bp.get("/auth/csrf")
def csrf_token():
    token = issue_csrf_token()
    response = jsonify({"csrf_token": token})
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        secure=bool(current_app.config.get("COOKIE_SECURE", False)),
        samesite=str(current_app.config.get("COOKIE_SAMESITE", "Lax")),
        path="/",
    )
    return response, 200


@auth_bp.post("/auth/register")
@limiter.limit("5 per hour")
def register():
    payload = RegisterRequest.model_validate(request.get_json(silent=True) or {})
    user, role_name, company_access = register_user(
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    return (
        jsonify(
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": role_name,
                "company_access": company_access,
            }
        ),
        201,
    )


@auth_bp.post("/auth/login")
@limiter.limit("5 per minute")
def login():
    payload = LoginRequest.model_validate(request.get_json(silent=True) or {})
    user, user_data = authenticate_user(payload.email, payload.password)
    access_token, refresh_token, _ = create_auth_session(user)
    body = {"user": user_data, "access_token": access_token}
    response = _set_auth_cookies(jsonify(body), access_token, refresh_token)
    return response, 200


@auth_bp.post("/auth/refresh")
@limiter.limit("20 per hour")
def refresh():
    refresh_token = request.cookies.get(REFRESH_COOKIE, "")
    if not refresh_token:
        raise UnauthorizedError("Refresh session is missing")
    access_token, rotated_refresh_token = refresh_auth_session(refresh_token)
    response = _set_auth_cookies(
        jsonify({"refreshed": True, "access_token": access_token}),
        access_token,
        rotated_refresh_token,
    )
    return response, 200


@auth_bp.post("/auth/logout")
def logout():
    revoke_auth_session(request.cookies.get(REFRESH_COOKIE))
    return _clear_auth_cookies(jsonify({"logged_out": True})), 200


@auth_bp.get("/auth/me")
@require_auth()
def me():
    user = db.session.get(User, g.current_user_id)
    if not user:
        raise NotFoundError("User not found")
    return jsonify(serialize_user(user)), 200


@auth_bp.get("/users")
@require_auth(("Administrator",))
def get_users():
    return jsonify(list_users()), 200
