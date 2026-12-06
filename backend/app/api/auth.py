from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.models.identity import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.auth_service import (
    authenticate_user,
    list_users,
    register_user,
    require_auth,
    serialize_user,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1")


@auth_bp.post("/auth/register")
def register():
    payload = RegisterRequest.model_validate(request.get_json(silent=True) or {})
    user, role_name, company_access = register_user(
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        role_name=payload.role,
        company_id=payload.company_id,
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
def login():
    payload = LoginRequest.model_validate(request.get_json(silent=True) or {})
    token, user_data = authenticate_user(payload.email, payload.password)
    return jsonify({"access_token": token, "token_type": "Bearer", "user": user_data}), 200


@auth_bp.get("/auth/me")
@require_auth()
def me():
    user = db.session.get(User, g.current_user_id)
    if not user:
        return jsonify({"error": "not_found", "message": "User not found"}), 404
    return jsonify(serialize_user(user)), 200


@auth_bp.get("/users")
@require_auth(("Administrator",))
def get_users():
    return jsonify(list_users()), 200
