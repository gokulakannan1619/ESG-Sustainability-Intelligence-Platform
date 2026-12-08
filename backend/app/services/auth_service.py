from __future__ import annotations

import hashlib
import hmac
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import wraps
from typing import Any

import bcrypt
import jwt
from flask import current_app, g, request
from pydantic import ValidationError

from app.exceptions.handlers import (
    AppError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
from app.extensions import db
from app.models.identity import Role, User, UserRole
from app.models.security import AuthSession, SecurityAuditEvent
from app.schemas.auth import RegisterRequest

VALID_ROLES = ("Administrator", "Sustainability Manager", "Reviewer", "Viewer")
ACCESS_COOKIE = "esg_access"
REFRESH_COOKIE = "esg_refresh"
CSRF_COOKIE = "esg_csrf"


def hash_password(plain_password: str) -> str:
    """Hash a password with bcrypt after SHA-256 prehashing to support long passwords."""
    digest = hashlib.sha256(plain_password.encode("utf-8")).digest()
    hashed = bcrypt.hashpw(digest, bcrypt.gensalt()).decode("utf-8")
    return f"sha256${hashed}"


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify both current prehashed bcrypt values and legacy direct bcrypt hashes."""
    try:
        if password_hash.startswith("sha256$"):
            digest = hashlib.sha256(plain_password.encode("utf-8")).digest()
            return bcrypt.checkpw(digest, password_hash.removeprefix("sha256$").encode("utf-8"))
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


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


def _session_expiry(session: AuthSession) -> datetime:
    expires_at = session.expires_at
    return expires_at.replace(tzinfo=UTC) if expires_at.tzinfo is None else expires_at


def _token(
    user: User,
    roles: list[str],
    company_ids: list[str],
    session_id: str,
    token_type: str,
    expires_at: datetime,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user.id,
        "email": user.email,
        "roles": roles,
        "company_ids": company_ids,
        "sid": session_id,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    if token_type == "refresh":
        payload["jti"] = secrets.token_urlsafe(24)
    return jwt.encode(payload, str(current_app.config["JWT_SECRET_KEY"]), algorithm="HS256")


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    try:
        claims = dict(
            jwt.decode(
                token,
                str(current_app.config["JWT_SECRET_KEY"]),
                algorithms=["HS256"],
                options={"require": ["exp", "sub", "sid", "type"]},
            )
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Authentication token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token") from exc
    if claims.get("type") != expected_type:
        raise UnauthorizedError("Invalid authentication token type")
    return claims


def _current_roles(user: User) -> tuple[list[str], list[str]]:
    roles = [user_role.role.name for user_role in user.user_roles]
    company_ids = [ur.company_id for ur in user.user_roles if ur.company_id]
    return roles, company_ids


def _record_security_event(
    event_type: str,
    user_id: str | None,
    details: dict[str, object] | None = None,
) -> None:
    db.session.add(
        SecurityAuditEvent(
            user_id=user_id,
            event_type=event_type,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string[:500] or None,
            details_json=details or {},
        )
    )


def create_auth_session(user: User) -> tuple[str, str, dict[str, Any]]:
    roles, company_ids = _current_roles(user)
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=int(current_app.config["JWT_REFRESH_EXPIRES_DAYS"]))
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash="",
        expires_at=expires_at,
        last_used_at=now,
    )
    db.session.add(session)
    db.session.flush()
    access_expiry = now + timedelta(minutes=int(current_app.config["JWT_ACCESS_EXPIRES_MINUTES"]))
    access_token = _token(user, roles, company_ids, session.id, "access", access_expiry)
    refresh_token = _token(user, roles, company_ids, session.id, "refresh", expires_at)
    session.refresh_token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    _record_security_event("auth.login", user.id)
    db.session.commit()
    return access_token, refresh_token, serialize_user(user)


def refresh_auth_session(refresh_token: str) -> tuple[str, str]:
    claims = decode_token(refresh_token, "refresh")
    session = (
        db.session.query(AuthSession).filter_by(id=claims["sid"]).with_for_update().one_or_none()
    )
    now = datetime.now(UTC)
    if (
        not session
        or session.user_id != claims["sub"]
        or session.revoked_at is not None
        or _session_expiry(session) <= now
        or not hmac.compare_digest(
            session.refresh_token_hash,
            hashlib.sha256(refresh_token.encode("utf-8")).hexdigest(),
        )
    ):
        raise UnauthorizedError("Refresh session is invalid or has been revoked")
    user = db.session.get(User, session.user_id)
    if not user or not user.is_active:
        raise UnauthorizedError("User account is inactive")

    roles, company_ids = _current_roles(user)
    access_expiry = now + timedelta(minutes=int(current_app.config["JWT_ACCESS_EXPIRES_MINUTES"]))
    access_token = _token(user, roles, company_ids, session.id, "access", access_expiry)
    new_refresh_token = _token(
        user, roles, company_ids, session.id, "refresh", _session_expiry(session)
    )
    session.refresh_token_hash = hashlib.sha256(new_refresh_token.encode("utf-8")).hexdigest()
    session.last_used_at = now
    _record_security_event("auth.refresh", user.id)
    db.session.commit()
    return access_token, new_refresh_token


def revoke_auth_session(refresh_token: str | None) -> None:
    if not refresh_token:
        return
    try:
        claims = jwt.decode(
            refresh_token,
            str(current_app.config["JWT_SECRET_KEY"]),
            algorithms=["HS256"],
            options={"verify_exp": False, "require": ["sub", "sid", "type"]},
        )
    except jwt.InvalidTokenError:
        return
    if claims.get("type") != "refresh":
        return
    session = db.session.get(AuthSession, claims["sid"])
    refresh_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    if (
        session
        and session.user_id == claims["sub"]
        and session.revoked_at is None
        and hmac.compare_digest(session.refresh_token_hash, refresh_hash)
    ):
        session.revoked_at = datetime.now(UTC)
        _record_security_event("auth.logout", session.user_id)
        db.session.commit()


def register_user(full_name: str, email: str, password: str) -> tuple[User, str, list[str]]:
    """Register a new workspace account with full Administrator access."""
    ensure_default_roles()
    normalized_email = email.strip().lower()
    if db.session.query(User).filter_by(email=normalized_email).first():
        raise ConflictError("An account with this email already exists")

    role = db.session.query(Role).filter_by(name="Administrator").one()
    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(password),
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserRole(user_id=user.id, role_id=role.id, company_id=None))
    db.session.commit()
    return user, role.name, []


def create_initial_admin(full_name: str, email: str, password: str) -> User:
    """Create the initial administrator only while the user table is empty."""
    try:
        payload = RegisterRequest.model_validate(
            {"full_name": full_name, "email": email, "password": password}
        )
    except ValidationError as exc:
        raise AppError(
            "Administrator details are invalid", details=exc.errors(include_url=False)
        ) from exc
    ensure_default_roles()
    if db.session.query(User.id).first():
        raise ConflictError(
            "Initial administrator setup is only available before user registration"
        )
    normalized_email = payload.email
    if db.session.query(User).filter_by(email=normalized_email).first():
        raise ConflictError("An account with this email already exists")
    role = db.session.query(Role).filter_by(name="Administrator").one()
    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserRole(user_id=user.id, role_id=role.id, company_id=None))
    db.session.commit()
    return user


def authenticate_user(email: str, password: str) -> tuple[User, dict[str, Any]]:
    """Authenticate credentials without exposing the stored password hash."""
    normalized_email = email.strip().lower()
    user = db.session.query(User).filter_by(email=normalized_email).first()
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        _record_security_event("auth.login_failed", None)
        db.session.commit()
        raise UnauthorizedError("Invalid email or password")
    user.last_login_at = datetime.now(UTC)
    db.session.commit()
    return user, serialize_user(user)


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
    return [serialize_user(user) for user in users]


def _audit_authenticated_action(user_id: str) -> None:
    _record_security_event(
        "api.mutation",
        user_id,
        {"method": request.method, "endpoint": request.endpoint or "unknown"},
    )
    db.session.commit()


def require_auth(
    allowed_roles: tuple[str, ...] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Require a valid, active server-side session and optional role membership."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            auth_header = request.headers.get("Authorization", "")
            token = (
                auth_header.split(" ", 1)[1].strip()
                if auth_header.startswith("Bearer ")
                else request.cookies.get(ACCESS_COOKIE, "")
            )
            if not token:
                raise UnauthorizedError("Authentication required")

            claims = decode_token(token, "access")
            session = db.session.get(AuthSession, claims["sid"])
            user = db.session.get(User, claims["sub"])
            if (
                not session
                or not user
                or session.user_id != user.id
                or session.revoked_at is not None
                or _session_expiry(session) <= datetime.now(UTC)
                or not user.is_active
            ):
                raise UnauthorizedError("Authentication session is invalid or has been revoked")
            g.current_user_id = user.id
            g.current_user_roles, g.current_company_ids = _current_roles(user)

            if allowed_roles and not any(role in allowed_roles for role in g.current_user_roles):
                raise ForbiddenError("Your role is not permitted to perform this action")
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                _audit_authenticated_action(user.id)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def _sign_csrf_nonce(nonce: str) -> str:
    secret = str(current_app.config.get("SECRET_KEY", "")).encode("utf-8")
    return hmac.new(secret, f"csrf:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()


def _is_valid_signed_csrf(token: str) -> bool:
    if "." not in token:
        return False
    nonce, sig = token.rsplit(".", 1)
    if not nonce or not sig:
        return False
    return hmac.compare_digest(sig, _sign_csrf_nonce(nonce))


def issue_csrf_token() -> str:
    nonce = secrets.token_urlsafe(24)
    return f"{nonce}.{_sign_csrf_nonce(nonce)}"


def validate_csrf_token() -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    header_token = request.headers.get("X-CSRF-Token", "")
    if not header_token:
        raise ForbiddenError("CSRF validation failed")
    if cookie_token:
        if not hmac.compare_digest(cookie_token, header_token):
            raise ForbiddenError("CSRF validation failed")
        return
    # Cross-origin deployments where browsers block third-party cookies still
    # require a server-signed X-CSRF-Token header (protected by CORS preflight)
    # and a matching Origin when an Origin header is present.
    origin = request.headers.get("Origin", "")
    allowed_origins = current_app.config.get("CORS_ORIGINS", [])
    host_origin = request.host_url.rstrip("/")
    if origin and origin != host_origin and origin not in allowed_origins:
        raise ForbiddenError("CSRF validation failed")
    if not _is_valid_signed_csrf(header_token):
        raise ForbiddenError("CSRF validation failed")


def check_company_access(company_id: str) -> None:
    """Verify the authenticated user has access to the requested company (if scoped)."""
    roles: list[str] = getattr(g, "current_user_roles", [])
    if "Administrator" in roles:
        return
    scoped_ids: list[str] = getattr(g, "current_company_ids", [])
    if scoped_ids and company_id not in scoped_ids:
        raise ForbiddenError("Access denied for this company")
