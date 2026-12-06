from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import wraps
from typing import Any

import bcrypt
import jwt
from flask import current_app, g, request

from app.exceptions.handlers import ConflictError, ForbiddenError, UnauthorizedError
from app.extensions import db
from app.models.identity import Role, User, UserRole

VALID_ROLES = ("Administrator", "Sustainability Manager", "Reviewer", "Viewer")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def ensure_default_roles() -> None:
    """Ensure the 4 core RBAC roles exist in the database."""
    descriptions = {
        "Administrator": "Full system configuration, user management, and company access",
        "Sustainability Manager": "Manage documents, questionnaires, calculations, and workflows",
        "Reviewer": "Approve/reject answers, resolve conflicts, and audit verification",
        "Viewer": "Read-only access to assigned company dashboards and reports",
    }
    existing = {r.name for r in db.session.query(Role).all()}
    created = False
    for role_name in VALID_ROLES:
        if role_name not in existing:
            db.session.add(Role(name=role_name, description=descriptions[role_name]))
            created = True
    if created:
        db.session.commit()


def create_access_token(user: User, roles: list[str], company_ids: list[str]) -> str:
    """Generate a signed JWT access token."""
    expires_minutes = int(current_app.config.get("JWT_ACCESS_EXPIRES_MINUTES", 60))
    now = datetime.now(UTC)
    payload = {
        "sub": user.id,
        "email": user.email,
        "roles": roles,
        "company_ids": company_ids,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    secret = str(current_app.config["JWT_SECRET_KEY"])
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode a JWT access token."""
    secret = str(current_app.config["JWT_SECRET_KEY"])
    try:
        return dict(jwt.decode(token, secret, algorithms=["HS256"]))
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Authentication token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token") from exc


def register_user(
    full_name: str,
    email: str,
    password: str,
    role_name: str = "Viewer",
    company_id: str | None = None,
) -> tuple[User, str, list[str]]:
    """Register a new local user and assign an RBAC role."""
    ensure_default_roles()
    normalized_email = email.strip().lower()
    if db.session.query(User).filter_by(email=normalized_email).first():
        raise ConflictError("An account with this email already exists")

    if role_name not in VALID_ROLES:
        role_name = "Viewer"

    role = db.session.query(Role).filter_by(name=role_name).one()
    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(password),
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()

    db.session.add(UserRole(user_id=user.id, role_id=role.id, company_id=company_id))
    db.session.commit()
    company_access = [company_id] if company_id else []
    return user, role.name, company_access


def authenticate_user(email: str, password: str) -> tuple[str, dict[str, Any]]:
    """Authenticate credentials and return (jwt_token, user_summary)."""
    normalized_email = email.strip().lower()
    user = db.session.query(User).filter_by(email=normalized_email).first()
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")

    user.last_login_at = datetime.now(UTC)
    db.session.commit()

    roles = [ur.role.name for ur in user.user_roles]
    company_ids = [ur.company_id for ur in user.user_roles if ur.company_id]
    token = create_access_token(user, roles, company_ids)
    return token, serialize_user(user)


def serialize_user(user: User) -> dict[str, Any]:
    """Serialize a User ORM record without password hashes."""
    roles = [ur.role.name for ur in user.user_roles]
    company_access = [ur.company_id for ur in user.user_roles if ur.company_id]
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": roles[0] if roles else "Viewer",
        "company_access": company_access,
        "active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


def list_users() -> list[dict[str, Any]]:
    users = db.session.query(User).order_by(User.created_at.desc()).all()
    return [serialize_user(u) for u in users]


def require_auth(
    allowed_roles: tuple[str, ...] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator enforcing JWT Bearer authentication and optional role check."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                raise UnauthorizedError("Missing Bearer authentication token")
            token = auth_header.split(" ", 1)[1].strip()
            claims = decode_access_token(token)
            g.current_user_id = claims["sub"]
            g.current_user_roles = claims.get("roles", [])
            g.current_company_ids = claims.get("company_ids", [])

            if allowed_roles and not any(r in allowed_roles for r in g.current_user_roles):
                raise ForbiddenError("Your role is not permitted to perform this action")
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def check_company_access(company_id: str) -> None:
    """Verify the authenticated user has access to the requested company (if scoped)."""
    roles: list[str] = getattr(g, "current_user_roles", [])
    if "Administrator" in roles:
        return
    scoped_ids: list[str] = getattr(g, "current_company_ids", [])
    if scoped_ids and company_id not in scoped_ids:
        raise ForbiddenError("Access denied for this company")
