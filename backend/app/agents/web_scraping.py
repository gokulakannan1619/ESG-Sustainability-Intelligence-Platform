from __future__ import annotations

import os
import threading
import time
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from app.agents.base import AgentInput, BaseAgent

_host_lock = threading.Lock()
_host_next_request_at: dict[str, float] = {}


def _wait_for_host(host: str, interval_seconds: float) -> None:
    with _host_lock:
        now = time.monotonic()
        request_at = max(now, _host_next_request_at.get(host, now))
        _host_next_request_at[host] = request_at + interval_seconds
    delay = request_at - now
    if delay > 0:
        time.sleep(delay)


class WebScrapingAgent(BaseAgent):
    agent_id = "web_scraping"
    name = "WebScrapingAgent"
    responsibility = (
        "Extracts permitted public webpage content while respecting robots.txt, rate limits, "
        "and access restrictions, recording URLs and retrieval timestamps."
    )
    tools = ["robots_checker", "rate_limiter", "beautifulsoup_parser"]
    input_schema = {"url": "string", "respect_robots": "boolean"}
    output_schema = {"text_blocks": "string[]", "retrieved_at": "datetime"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        url = str(agent_input.payload.get("url", "")).strip()
        if not url:
            return {"summary": "No external URL provided; skipped web scraping", "text_blocks": []}

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Only http/https URLs are permitted")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are not permitted")

        user_agent = os.getenv("WEB_SCRAPE_USER_AGENT", "ESGIntelligenceAI/1.0")
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        timeout = max(1, int(os.getenv("WEB_REQUEST_TIMEOUT_SECONDS", "15")))
        min_interval = max(0.0, float(os.getenv("WEB_SCRAPE_MIN_INTERVAL_SECONDS", "1")))
        _wait_for_host(parsed.netloc.lower(), min_interval)
        robots_response = requests.get(
            robots_url,
            headers={"User-Agent": user_agent},
            timeout=timeout,
        )
        rp = RobotFileParser()
        rp.set_url(robots_url)
        if robots_response.status_code == 404:
            crawl_delay = None
        else:
            if robots_response.status_code in (401, 403):
                raise PermissionError(f"robots.txt access is denied for {url}")
            robots_response.raise_for_status()
            rp.parse(robots_response.text.splitlines())
            if not rp.can_fetch(user_agent, url):
                raise PermissionError(f"robots.txt disallows scraping {url}")
            crawl_delay = rp.crawl_delay(user_agent)

        _wait_for_host(parsed.netloc.lower(), max(min_interval, float(crawl_delay or 0)))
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
