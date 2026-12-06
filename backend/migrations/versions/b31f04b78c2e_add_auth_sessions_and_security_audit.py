"""Add revocable authentication sessions and security audit events.

Revision ID: b31f04b78c2e
Revises: 85688f61a35f
"""

import sqlalchemy as sa
from alembic import op

revision = "b31f04b78c2e"
down_revision = "85688f61a35f"
branch_labels = None
depends_on = None


def _table_exists(table_name):
    if op.get_context().as_sql:
        return True
    return sa.inspect(op.get_bind()).has_table(table_name)


def _index_exists(table_name, index_name):
    if op.get_context().as_sql:
        return False
    return any(
        index["name"] == index_name for index in sa.inspect(op.get_bind()).get_indexes(table_name)
    )


def _ensure_columns(table_name, expected_columns):
    if op.get_context().as_sql:
        return
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}
    missing_columns = sorted(set(expected_columns) - columns)
    if missing_columns:
        raise RuntimeError(
            f"Cannot resume migration: {table_name} is missing columns "
            f"{', '.join(missing_columns)}."
        )


def upgrade():
    if not _table_exists("auth_sessions"):
        op.create_table(
            "auth_sessions",
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("refresh_token_hash", sa.String(length=64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    _ensure_columns(
        "auth_sessions",
        (
            "user_id",
            "refresh_token_hash",
            "expires_at",
            "revoked_at",
            "last_used_at",
            "id",
            "created_at",
            "updated_at",
        ),
    )
    if not _index_exists("auth_sessions", "ix_auth_sessions_user_expires"):
        op.create_index(
            "ix_auth_sessions_user_expires",
            "auth_sessions",
            ["user_id", "expires_at"],
            unique=False,
        )
    if not _table_exists("security_audit_events"):
        op.create_table(
            "security_audit_events",
            sa.Column("user_id", sa.String(length=36), nullable=True),
            sa.Column("event_type", sa.String(length=80), nullable=False),
            sa.Column("ip_address", sa.String(length=45), nullable=True),
            sa.Column("user_agent", sa.String(length=500), nullable=True),
            sa.Column("details_json", sa.JSON(), nullable=False),
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _ensure_columns(
        "security_audit_events",
        (
            "user_id",
            "event_type",
            "ip_address",
            "user_agent",
            "details_json",
            "id",
            "created_at",
            "updated_at",
        ),
    )
    if not _index_exists("security_audit_events", "ix_security_audit_events_created"):
        op.create_index(
            "ix_security_audit_events_created",
            "security_audit_events",
            ["created_at"],
            unique=False,
        )


def downgrade():
    if _table_exists("security_audit_events"):
        if _index_exists("security_audit_events", "ix_security_audit_events_created"):
            op.drop_index(
                "ix_security_audit_events_created",
                table_name="security_audit_events",
            )
        op.drop_table("security_audit_events")
    if _table_exists("auth_sessions"):
        if _index_exists("auth_sessions", "ix_auth_sessions_user_expires"):
            op.drop_index(
                "ix_auth_sessions_user_expires",
                table_name="auth_sessions",
            )
        op.drop_table("auth_sessions")
