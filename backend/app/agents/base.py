from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from app.extensions import db
from app.models.agents import AgentLog

logger = logging.getLogger(__name__)


class AgentInput(BaseModel):
    workflow_id: str
    company_id: str
    objective: str
    reporting_year: int = 2025
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentOutput(BaseModel):
    agent_name: str
    success: bool
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    tokens_used: int | None = None
    retry_number: int = 0
    error: str | None = None


class AgentToolRegistry:
    """Central registry of tools available to autonomous agents."""

    def __init__(self) -> None:
        self._tools: dict[str, str] = {}

    def register(self, name: str, description: str) -> None:
        self._tools[name] = description

    def list_tools(self) -> dict[str, str]:
        return dict(self._tools)


class AgentLogger:
    """Adds agent execution logs to the caller's active database transaction."""

    @staticmethod
    def log(
        workflow_id: str,
        agent_name: str,
        message: str,
        level: str = "INFO",
        log_type: str = "agent",
        tool_name: str | None = None,
        duration_ms: int | None = None,
        tokens_used: int | None = None,
        retry_number: int = 0,
    ) -> None:
        logger.log(
            logging.ERROR if level == "ERROR" else logging.INFO,
            "[%s] %s: %s",
            workflow_id,
            agent_name,
            message,
        )
        entry = AgentLog(
            workflow_id=workflow_id,
            agent_name=agent_name,
            log_type=log_type,
            level=level,
            tool_name=tool_name,
            message=message,
            duration_ms=duration_ms,
            tokens_used=tokens_used,
            retry_number=retry_number,
        )
        db.session.add(entry)


class AgentErrorHandler:
    """Classifies recoverable vs non-recoverable agent errors."""

    RECOVERABLE_TYPES = (TimeoutError, ConnectionError, RuntimeError)

    @classmethod
    def is_recoverable(cls, exc: Exception) -> bool:
        return isinstance(exc, cls.RECOVERABLE_TYPES)


class BaseAgent(ABC):
    """Base class for all 12 autonomous ESG Intelligence agents."""

    agent_id: str = ""
    name: str = ""
    responsibility: str = ""
    tools: list[str] = []
    input_schema: dict[str, str] = {}
    output_schema: dict[str, str] = {}

    @abstractmethod
    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        """Run the agent's single-responsibility logic and return structured data."""

    def run(self, agent_input: AgentInput, retry_number: int = 0) -> AgentOutput:
        start = time.perf_counter()
        try:
            data = self.execute(agent_input)
            duration_ms = max(1, int((time.perf_counter() - start) * 1000))
            raw_tokens = data.get("tokens_used")
            tokens_used = (
                raw_tokens
                if isinstance(raw_tokens, int)
                and not isinstance(raw_tokens, bool)
                and raw_tokens >= 0
                else None
            )
            AgentLogger.log(
                workflow_id=agent_input.workflow_id,
                agent_name=self.name,
                message=str(data.get("summary", f"{self.name} completed")),
                level="INFO",
                tool_name=self.tools[0] if self.tools else None,
                duration_ms=duration_ms,
                tokens_used=tokens_used,
                retry_number=retry_number,
            )
            return AgentOutput(
                agent_name=self.name,
                success=True,
                summary=str(data.get("summary", f"{self.name} completed")),
                data=data,
                duration_ms=duration_ms,
                tokens_used=tokens_used,
            )
        except Exception as exc:
            duration_ms = max(1, int((time.perf_counter() - start) * 1000))
            AgentLogger.log(
                workflow_id=agent_input.workflow_id,
                agent_name=self.name,
                message=f"Execution failed: {exc}",
                level="ERROR",
                log_type="error",
                duration_ms=duration_ms,
                retry_number=retry_number,
            )
            return AgentOutput(
                agent_name=self.name,
                success=False,
                summary=f"{self.name} failed",
                duration_ms=duration_ms,
                error=str(exc),
            )


class AgentRegistry:
    """Centralized registry of all 12 autonomous agents."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        self._agents[agent.agent_id] = agent

    def get(self, agent_id: str) -> BaseAgent | None:
        return self._agents.get(agent_id)

    def all(self) -> list[BaseAgent]:
        return list(self._agents.values())


class AgentExecutionService:
    """Executes registered agents with retry support for recoverable errors."""

    def __init__(self, registry: AgentRegistry) -> None:
        self.registry = registry

    def run_agent(
        self, agent_id: str, agent_input: AgentInput, max_retries: int = 1
    ) -> AgentOutput:
        agent = self.registry.get(agent_id)
        if not agent:
            return AgentOutput(
                agent_name=agent_id,
                success=False,
                summary="Agent not registered",
                error=f"Unknown agent_id: {agent_id}",
            )
        attempt = 0
        while True:
            out = agent.run(agent_input, retry_number=attempt)
            if out.success or attempt >= max_retries:
                out.retry_number = attempt
                return out
            attempt += 1
