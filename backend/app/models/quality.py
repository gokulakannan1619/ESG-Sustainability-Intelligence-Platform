from __future__ import annotations

from sqlalchemy import JSON, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class QualityEvaluation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "quality_evaluations"

    company_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False)
    extraction_accuracy_pct: Mapped[float | None] = mapped_column(Float)
    autofill_accuracy_pct: Mapped[float | None] = mapped_column(Float)
    evidence_coverage_pct: Mapped[float | None] = mapped_column(Float)
    validation_pass_rate_pct: Mapped[float | None] = mapped_column(Float)
    expected_metrics: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expected_answers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details_json: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
