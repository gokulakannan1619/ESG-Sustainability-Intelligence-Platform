"""Persist ground-truth quality evaluation results.

Revision ID: e2f38d4a0b61
Revises: d94b16a207ce
"""

import sqlalchemy as sa
from alembic import op

revision = "e2f38d4a0b61"
down_revision = "d94b16a207ce"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    existing_tables = inspector.get_table_names()
    if "quality_evaluations" not in existing_tables:
        op.create_table(
            "quality_evaluations",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), nullable=False),
            sa.Column("reporting_year", sa.Integer(), nullable=False),
            sa.Column("extraction_accuracy_pct", sa.Float(), nullable=True),
            sa.Column("autofill_accuracy_pct", sa.Float(), nullable=True),
            sa.Column("evidence_coverage_pct", sa.Float(), nullable=True),
            sa.Column("validation_pass_rate_pct", sa.Float(), nullable=True),
            sa.Column("expected_metrics", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("expected_answers", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("details_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    else:
        existing_columns = {
            column["name"] for column in inspector.get_columns("quality_evaluations")
        }
        required_columns = {
            "id",
            "company_id",
            "reporting_year",
            "extraction_accuracy_pct",
            "autofill_accuracy_pct",
            "evidence_coverage_pct",
            "validation_pass_rate_pct",
            "expected_metrics",
            "expected_answers",
            "details_json",
            "created_at",
            "updated_at",
        }
        missing_columns = required_columns - existing_columns
        if missing_columns:
            raise RuntimeError(
                "quality_evaluations exists without required columns: "
                + ", ".join(sorted(missing_columns))
            )


def downgrade():
    if "quality_evaluations" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("quality_evaluations")
