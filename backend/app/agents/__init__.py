from __future__ import annotations

from app.agents.base import AgentExecutionService, AgentRegistry
from app.agents.calculation import CalculationAgent
from app.agents.compliance import ComplianceAgent
from app.agents.document_extraction import DocumentExtractionAgent
from app.agents.esg_mapping import ESGMappingAgent
from app.agents.orchestrator import OrchestratorAgent
from app.agents.planner import PlannerAgent
from app.agents.rag import RAGAgent
from app.agents.report_generation import ReportGenerationAgent
from app.agents.research import ResearchAgent
from app.agents.verification import VerificationAgent
from app.agents.web_scraping import WebScrapingAgent
from app.agents.web_search import WebSearchAgent


def build_agent_registry() -> AgentRegistry:
    """Instantiate and register all 12 autonomous ESG Intelligence agents."""
    registry = AgentRegistry()
    for agent in (
        OrchestratorAgent(),
        PlannerAgent(),
        ResearchAgent(),
        WebSearchAgent(),
        WebScrapingAgent(),
        DocumentExtractionAgent(),
        ESGMappingAgent(),
        RAGAgent(),
        CalculationAgent(),
        ComplianceAgent(),
        VerificationAgent(),
        ReportGenerationAgent(),
    ):
        registry.register(agent)
    return registry


AGENT_REGISTRY = build_agent_registry()
AGENT_EXECUTOR = AgentExecutionService(AGENT_REGISTRY)
