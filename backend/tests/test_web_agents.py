from __future__ import annotations

import socket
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


@pytest.fixture(autouse=True)
def mock_public_dns(monkeypatch):
    monkeypatch.setattr(
        "app.agents.web_scraping.socket.getaddrinfo",
        lambda _host, port, **_kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", port))
        ],
    )


def test_web_search_falls_back_to_public_search_without_tavily_key(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    requested: dict[str, Any] = {}

    class SearchResponse:
        status_code = 200
        text = """
        <div class="result">
          <a class="result__a" href="https://example.com/discovered-report">ESG Report</a>
          <a class="result__snippet">Annual sustainability disclosure</a>
        </div>
        """

        def raise_for_status(self):
            return None

    def fake_get(url, *, params, headers, timeout):
        requested.update(url=url, params=params, headers=headers, timeout=timeout)
        return SearchResponse()

    monkeypatch.setattr("app.agents.web_search.requests.get", fake_get)
    result = WebSearchAgent().execute(
        _agent_input(
            {
                "query": "Example sustainability report",
                "urls": [
                    "https://example.com/report",
                    "javascript:alert(1)",
                    "not a URL",
                ],
            }
        )
    )

    assert requested["url"] == "https://html.duckduckgo.com/html/"
    assert requested["params"] == {"q": "Example sustainability report"}
    assert result["search_available"] is True
    assert result["search_provider"] == "duckduckgo"
    assert result["candidate_urls"] == ["https://example.com/report"]
    assert result["discovered_urls"][0]["url"] == "https://example.com/discovered-report"
    assert result["discovered_urls"][0]["provider"] == "duckduckgo"
    assert result["discovered_urls"][0]["snippet"] == "Annual sustainability disclosure"


def test_web_search_surfaces_provider_challenges_without_losing_supplied_urls(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    class ChallengeResponse:
        status_code = 202
        text = "<html><body>anomaly-modal challenge</body></html>"

        def raise_for_status(self):
            return None

    monkeypatch.setattr(
        "app.agents.web_search.requests.get",
        lambda *_args, **_kwargs: ChallengeResponse(),
    )

    result = WebSearchAgent().execute(
        _agent_input(
            {
                "query": "Example sustainability report",
                "urls": ["https://example.com/report"],
            }
        )
    )
    assert result["search_available"] is False
    assert result["candidate_urls"] == ["https://example.com/report"]
    assert result["discovered_urls"] == []
    assert "proceeding with 1 supplied URL" in result["summary"]

    with pytest.raises(RuntimeError, match="Configure TAVILY_API_KEY"):
        WebSearchAgent().execute(_agent_input({"query": "Example sustainability report"}))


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


def test_web_scraping_follows_same_origin_pagination_and_keeps_page_urls(monkeypatch):
    class Response:
        status_code = 404

        def __init__(self, text: str = ""):
            self.text = text

        def raise_for_status(self):
            return None

    requested_urls: list[str] = []

    def fake_get(url, **kwargs):
        requested_urls.append(url)
        if url.endswith("/robots.txt"):
            return Response()
        if url == "https://example.com/report":
            return Response('<main><h1>Climate</h1><a rel="next" href="?page=2">Next</a></main>')
        return Response("<main><p>Scope 2 emissions evidence</p></main>")

    monkeypatch.setattr("app.agents.web_scraping.requests.get", fake_get)
    monkeypatch.setattr("app.agents.web_scraping._wait_for_host", lambda *_args: None)

    result = WebScrapingAgent().execute(
        _agent_input({"url": "https://example.com/report", "max_pages": 2})
    )

    assert [page["url"] for page in result["pages"]] == [
        "https://example.com/report",
        "https://example.com/report?page=2",
    ]
    assert result["text_blocks"] == ["Climate", "Scope 2 emissions evidence"]
    assert requested_urls.count("https://example.com/robots.txt") == 2


def test_web_scraping_reports_truncated_large_pages_explicitly(monkeypatch):
    class Response:
        status_code = 404

        def __init__(self, text: str = ""):
            self.text = text

        def raise_for_status(self):
            return None

    def fake_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            return Response()
        paragraphs = "".join(f"<p>Evidence block {index}</p>" for index in range(1001))
        return Response(f"<main>{paragraphs}</main>")

    monkeypatch.setattr("app.agents.web_scraping.requests.get", fake_get)
    monkeypatch.setattr("app.agents.web_scraping._wait_for_host", lambda *_args: None)

    result = WebScrapingAgent().execute(_agent_input({"url": "https://example.com/report"}))

    assert len(result["pages"][0]["text_blocks"]) == 1000
    assert result["pages"][0]["blocks_found"] == 1001
    assert result["pages"][0]["blocks_truncated"] is True
    assert result["rendering_mode"] == "static_html"


def test_web_scraping_rejects_private_addresses_and_redirects(monkeypatch):
    requested_urls: list[str] = []

    class RedirectResponse:
        status_code = 302
        headers = {"Location": "http://127.0.0.1/admin"}

        def raise_for_status(self):
            return None

    def fake_get(url, **_kwargs):
        requested_urls.append(url)
        return RedirectResponse()

    monkeypatch.setattr("app.agents.web_scraping.requests.get", fake_get)
    monkeypatch.setattr("app.agents.web_scraping._wait_for_host", lambda *_args: None)

    with pytest.raises(ValueError, match="public IP"):
        WebScrapingAgent().execute(_agent_input({"url": "http://127.0.0.1/private"}))

    with pytest.raises(ValueError, match="Redirects from robots.txt"):
        WebScrapingAgent().execute(_agent_input({"url": "https://example.com/report"}))

    assert requested_urls == ["https://example.com/robots.txt"]
