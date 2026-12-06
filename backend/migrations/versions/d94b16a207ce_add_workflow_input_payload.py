"""Persist workflow source inputs for retries and resume.

Revision ID: d94b16a207ce
Revises: b31f04b78c2e
"""

import sqlalchemy as sa
from alembic import op

revision = "d94b16a207ce"
down_revision = "b31f04b78c2e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "workflow_runs",
        sa.Column(
            "input_payload_json",
            sa.JSON(),
            nullable=True,
        ),
    )
    op.execute(
        "UPDATE workflow_runs SET input_payload_json = '{}' WHERE input_payload_json IS NULL"
    )
    op.alter_column(
        "workflow_runs",
        "input_payload_json",
        existing_type=sa.JSON(),
        nullable=False,
    )


def downgrade():
    op.drop_column("workflow_runs", "input_payload_json")
