from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class EmissionFactor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "emission_factors"
    __table_args__ = (Index("ix_emission_factors_scope", "scope", "geography"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    factor_value: Mapped[float] = mapped_column(Float, nullable=False)
    factor_unit: Mapped[str] = mapped_column(String(64), nullable=False)
    activity_unit: Mapped[str] = mapped_column(String(64), nullable=False)
    geography: Mapped[str] = mapped_column(String(100), nullable=False)
    reporting_period: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)


class Calculation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "calculations"
    __table_args__ = (Index("ix_calculations_company_year", "company_id", "reporting_year"),)

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    facility_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )
    emission_factor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("emission_factors.id", ondelete="RESTRICT"), nullable=False
    )
    scope: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    activity_data: Mapped[float] = mapped_column(Float, nullable=False)
    activity_unit: Mapped[str] = mapped_column(String(64), nullable=False)
    factor_value_snapshot: Mapped[float] = mapped_column(Float, nullable=False)
    factor_source: Mapped[str] = mapped_column(String(120), nullable=False)
    factor_version: Mapped[str] = mapped_column(String(64), nullable=False)
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False)
    result_tco2e: Mapped[float] = mapped_column(Float, nullable=False)
    result_unit: Mapped[str] = mapped_column(String(32), default="tCO2e", nullable=False)
    lineage_json: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)


class ComplianceFramework(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "compliance_frameworks"
    __table_args__ = (UniqueConstraint("code", "version", name="uq_framework_code_version"),)

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)


class FrameworkRequirement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "framework_requirements"
    __table_args__ = (
        UniqueConstraint("framework_id", "requirement_code", name="uq_framework_req_code"),
    )

    framework_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("compliance_frameworks.id", ondelete="CASCADE"), nullable=False
    )
    requirement_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    applicability_rule: Mapped[str | None] = mapped_column(Text)


class ComplianceResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "compliance_results"
    __table_args__ = (Index("ix_compliance_results_company_year", "company_id", "reporting_year"),)

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    requirement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("framework_requirements.id", ondelete="CASCADE"), nullable=False
    )
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False)
    applicable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    material: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Missing Information", nullable=False)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    assessment_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Conflict(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "conflicts"
    __table_args__ = (Index("ix_conflicts_company_status", "company_id", "status"),)

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(200), nullable=False)
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False)
    left_evidence_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("evidence.id", ondelete="SET NULL"), nullable=True
    )
    right_evidence_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("evidence.id", ondelete="SET NULL"), nullable=True
    )
    difference_summary: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Open", nullable=False)
    reviewer_decision: Mapped[str | None] = mapped_column(String(64))
    resolution_explanation: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Approval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "approvals"
    __table_args__ = (Index("ix_approvals_answer", "answer_id"),)

    answer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("answers.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)


class AuditLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_company", "company_id"),)

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[str | None] = mapped_column(String(36))
    workflow_id: Mapped[str | None] = mapped_column(String(36))
    agent_task: Mapped[str] = mapped_column(String(120), nullable=False)
    source_document: Mapped[str | None] = mapped_column(String(255))
    evidence_ref: Mapped[str | None] = mapped_column(String(255))
    extracted_metric: Mapped[str | None] = mapped_column(String(255))
    calculation_ref: Mapped[str | None] = mapped_column(String(120))
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_name: Mapped[str | None] = mapped_column(String(150))
    final_answer_summary: Mapped[str | None] = mapped_column(Text)


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reports"
    __table_args__ = (Index("ix_reports_company_year", "company_id", "reporting_year"),)

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_format: Mapped[str] = mapped_column(String(16), nullable=False)
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Ready", nullable=False)
