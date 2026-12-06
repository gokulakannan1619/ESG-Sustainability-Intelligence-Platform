from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from app.agents.base import AgentInput, BaseAgent


class WebScrapingAgent(BaseAgent):
    agent_id = "web_scraping"
    name = "WebScrapingAgent"
    responsibility = (
        "Extracts permitted public webpage content while respecting robots.txt, rate limits, "
        "and access restrictions, recording URLs and retrieval timestamps."
    )
    tools = ["robots_checker", "beautifulsoup_parser", "playwright_renderer"]
    input_schema = {"url": "string", "respect_robots": "boolean"}
    output_schema = {"text_blocks": "string[]", "retrieved_at": "datetime"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        url = str(agent_input.payload.get("url", "")).strip()
        if not url:
            return {"summary": "No external URL provided; skipped web scraping", "text_blocks": []}

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Only http/https URLs are permitted")

        user_agent = os.getenv("WEB_SCRAPE_USER_AGENT", "ESGIntelligenceAI/1.0")
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = RobotFileParser()
        rp.set_url(robots_url)
        try:
            rp.read()
            if not rp.can_fetch(user_agent, url):
                raise PermissionError(f"robots.txt disallows scraping {url}")
        except PermissionError:
            raise
        except Exception:
            pass

        timeout = int(os.getenv("WEB_REQUEST_TIMEOUT_SECONDS", "15"))
        resp = requests.get(url, headers={"User-Agent": user_agent}, timeout=timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        blocks = [
            p.get_text(" ", strip=True)
            for p in soup.find_all(["p", "h1", "h2", "li"])
            if p.get_text(strip=True)
        ]
        return {
            "summary": f"Extracted {len(blocks)} text blocks from {url}",
            "url": url,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "text_blocks": blocks[:50],
        }
