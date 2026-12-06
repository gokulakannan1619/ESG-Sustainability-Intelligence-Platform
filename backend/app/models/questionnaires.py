from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Questionnaire(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "questionnaires"
    __table_args__ = (Index("ix_questionnaires_company_year", "company_id", "reporting_year"),)

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False)
    source_filename: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    questions: Mapped[list[Question]] = relationship(
        back_populates="questionnaire", cascade="all, delete-orphan"
    )


class Question(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (Index("ix_questions_questionnaire", "questionnaire_id"),)

    questionnaire_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("questionnaires.id", ondelete="CASCADE"), nullable=False
    )
    question_code: Mapped[str] = mapped_column(String(64), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="Environmental", nullable=False)
    mapped_metric: Mapped[str | None] = mapped_column(String(200))
    semantic_tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    questionnaire: Mapped[Questionnaire] = relationship(back_populates="questions")
    answers: Mapped[list[Answer]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )


class Answer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "answers"
    __table_args__ = (
        Index("ix_answers_question", "question_id"),
        Index("ix_answers_status", "status"),
    )

    question_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    answer_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Not Started", nullable=False)
    reporting_period: Mapped[str] = mapped_column(String(50), nullable=False)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    source_refs_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False)
    reviewer_status: Mapped[str] = mapped_column(String(40), default="Pending", nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    calculation_id: Mapped[str | None] = mapped_column(String(36))
    has_conflict: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    question: Mapped[Question] = relationship(back_populates="answers")
