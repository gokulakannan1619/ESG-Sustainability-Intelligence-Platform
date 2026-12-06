from __future__ import annotations

from typing import Any

import pytest

from app.agents.base import AgentInput
from app.agents.web_scraping import WebScrapingAgent
from app.agents.web_search import WebSearchAgent


def _agent_input(payload: dict[str, Any]) -> AgentInput:
    return AgentInput(
        workflow_id="workflow-test",
        company_id="company-test",
        objective="Find sustainability evidence",
        payload=payload,
    )


def test_web_search_does_not_report_supplied_urls_as_discovered_results(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    result = WebSearchAgent().execute(
        _agent_input(
            {
                "urls": [
                    "https://example.com/report",
                    "javascript:alert(1)",
                    "not a URL",
                ]
            }
        )
    )

    assert result["search_available"] is False
    assert result["candidate_urls"] == ["https://example.com/report"]
    assert result["discovered_urls"] == []


def test_web_search_returns_tavily_results_with_source_metadata(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key-not-a-secret")
    captured_request: dict[str, Any] = {}

    class SearchResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {
                        "url": "https://example.com/report",
                        "title": "ESG Report",
                        "content": "Published report details",
                        "score": 0.91,
                    },
                    {
                        "url": "https://example.com/report",
                        "title": "Duplicate result",
                        "content": "Duplicate content",
                        "score": 0.8,
                    },
                    {"url": "javascript:alert(1)", "title": "Invalid"},
                ]
            }

    def fake_post(url, json, timeout):
        captured_request.update(json)
        captured_request["url"] = url
        captured_request["timeout"] = timeout
        return SearchResponse()

    monkeypatch.setattr("app.agents.web_search.requests.post", fake_post)
    result = WebSearchAgent().execute(
        _agent_input({"query": "Example sustainability report", "max_results": 3})
    )

    assert captured_request["url"] == "https://api.tavily.com/search"
    assert captured_request["api_key"] == "test-key-not-a-secret"
    assert captured_request["query"] == "Example sustainability report"
    assert result["search_available"] is True
    assert result["discovered_urls"] == [
        {
            "url": "https://example.com/report",
            "title": "ESG Report",
            "snippet": "Published report details",
            "score": 0.91,
            "provider": "tavily",
            "retrieved_at": result["retrieved_at"],
        }
    ]


def test_web_scraping_respects_robots_disallow_and_skips_page_fetch(monkeypatch):
    class RobotsResponse:
        status_code = 200
        text = "User-agent: *\nDisallow: /"

        def raise_for_status(self):
            return None

    requested_urls: list[str] = []

    def fake_get(url, **kwargs):
        requested_urls.append(url)
        return RobotsResponse()

    monkeypatch.setattr("app.agents.web_scraping.requests.get", fake_get)
    monkeypatch.setattr("app.agents.web_scraping._wait_for_host", lambda *_args: None)

    with pytest.raises(PermissionError, match="robots.txt disallows"):
        WebScrapingAgent().execute(_agent_input({"url": "https://example.com/report"}))

    assert requested_urls == ["https://example.com/robots.txt"]


def test_web_scraping_extracts_text_after_robots_allows(monkeypatch):
    class Response:
        def __init__(self, status_code: int, text: str):
            self.status_code = status_code
            self.text = text

        def raise_for_status(self):
            return None

    def fake_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            return Response(200, "User-agent: *\nAllow: /")
        return Response(200, "<h1>Climate</h1><p>Annual emissions report</p>")

    monkeypatch.setattr("app.agents.web_scraping.requests.get", fake_get)
    monkeypatch.setattr("app.agents.web_scraping._wait_for_host", lambda *_args: None)

    result = WebScrapingAgent().execute(_agent_input({"url": "https://example.com/report"}))

    assert result["text_blocks"] == ["Climate", "Annual emissions report"]
    assert result["url"] == "https://example.com/report"
