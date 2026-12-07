"""Promote existing Viewer accounts to Administrator for full workspace access.

Revision ID: f1a2b3c4d5e6
Revises: e2f38d4a0b61
"""

import sqlalchemy as sa
from alembic import op

revision = "f1a2b3c4d5e6"
down_revision = "e2f38d4a0b61"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    admin_row = conn.execute(
        sa.text("SELECT id FROM roles WHERE name = 'Administrator' LIMIT 1")
    ).fetchone()
    viewer_row = conn.execute(
        sa.text("SELECT id FROM roles WHERE name = 'Viewer' LIMIT 1")
    ).fetchone()
    if admin_row and viewer_row:
        conn.execute(
            sa.text("UPDATE user_roles SET role_id = :admin_id WHERE role_id = :viewer_id"),
            {"admin_id": admin_row[0], "viewer_id": viewer_row[0]},
        )


def downgrade():
    pass
