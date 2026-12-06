from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent


class WebSearchAgent(BaseAgent):
    agent_id = "web_search"
    name = "WebSearchAgent"
    responsibility = (
        "Searches permitted public web sources for sustainability reports and company disclosures "
        "while recording URL and retrieval metadata."
    )
    tools = ["public_web_search", "url_metadata_recorder"]
    input_schema = {"company_name": "string", "query": "string", "max_results": "number"}
    output_schema = {"discovered_urls": "WebSourceRecord[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        target_urls = list(agent_input.payload.get("urls", []))
        return {
            "summary": f"Prepared {len(target_urls)} permitted public source URL(s) for retrieval",
            "discovered_urls": target_urls,
        }
