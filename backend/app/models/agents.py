from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Agent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agents"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    responsibility: Mapped[str] = mapped_column(Text, nullable=False)
    registration_status: Mapped[str] = mapped_column(
        String(32), default="Registered", nullable=False
    )
    input_schema_json: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    output_schema_json: Mapped[dict[str, object]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    tools: Mapped[list[AgentTool]] = relationship(
        back_populates="agent", cascade="all, delete-orphan"
    )


class AgentTool(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_tools"
    __table_args__ = (Index("ix_agent_tools_agent", "agent_id"),)

    agent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False
    )
    tool_name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))

    agent: Mapped[Agent] = relationship(back_populates="tools")


class WorkflowRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "workflow_runs"
    __table_args__ = (
        Index("ix_workflows_company", "company_id"),
        Index("ix_workflows_status", "status"),
    )

    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    input_payload_json: Mapped[dict[str, object]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    agent_sequence_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    checkpoints_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    current_checkpoint: Mapped[str | None] = mapped_column(String(120))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    token_usage: Mapped[int | None] = mapped_column(Integer)
    tool_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    measurable_cost_usd: Mapped[float | None] = mapped_column(Float)
    error_message: Mapped[str | None] = mapped_column(Text)

    logs: Mapped[list[AgentLog]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )


class AgentLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_logs"
    __table_args__ = (
        Index("ix_agent_logs_workflow", "workflow_id"),
        Index("ix_agent_logs_level", "level"),
    )

    workflow_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    task_id: Mapped[str | None] = mapped_column(String(64))
    log_type: Mapped[str] = mapped_column(String(32), default="agent", nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="INFO", nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    input_ref: Mapped[str | None] = mapped_column(String(255))
    output_ref: Mapped[str | None] = mapped_column(String(255))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    tokens_used: Mapped[int | None] = mapped_column(Integer)
    retry_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    workflow: Mapped[WorkflowRun] = relationship(back_populates="logs")
