from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from app.agents.base import AgentInput, BaseAgent
from app.extensions import db
from app.models.identity import Company

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
DUCKDUCKGO_SEARCH_URL = "https://html.duckduckgo.com/html/"


class PublicSearchUnavailableError(RuntimeError):
    pass


def _search_duckduckgo(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    response = requests.get(
        DUCKDUCKGO_SEARCH_URL,
        params={"q": query},
        headers={"User-Agent": "ESGIntelligenceAI/1.0 (public sustainability research)"},
        timeout=timeout,
    )
    if response.status_code == 202 or "anomaly-modal" in response.text.lower():
        raise PublicSearchUnavailableError(
            "DuckDuckGo blocked automated search. Configure TAVILY_API_KEY or provide public URLs."
        )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for result in soup.select(".result"):
        link = result.select_one(".result__a")
        if not link:
            continue
        href = link.get("href")
        if not isinstance(href, str) or not href:
            continue

        parsed = urlparse(urljoin(DUCKDUCKGO_SEARCH_URL, href))
        target_url = parse_qs(parsed.query).get("uddg", [None])[0]
        if not target_url:
            target_url = parsed.geturl()
        target = urlparse(target_url)
        if target.scheme not in ("http", "https") or not target.netloc or target_url in seen_urls:
            continue

        title = link.get_text(" ", strip=True)
        snippet_element = result.select_one(".result__snippet")
        snippet = snippet_element.get_text(" ", strip=True) if snippet_element else ""
        seen_urls.add(target_url)
        results.append(
            {
                "url": target_url,
                "title": title,
                "snippet": snippet[:1500],
                "score": None,
                "provider": "duckduckgo",
            }
        )
        if len(results) >= max_results:
            break
    return results


class WebSearchAgent(BaseAgent):
    agent_id = "web_search"
    name = "WebSearchAgent"
    responsibility = (
        "Searches permitted public web sources for sustainability reports and company disclosures "
        "while recording URL and retrieval metadata."
    )
    tools = ["public_web_search", "url_metadata_recorder"]
    input_schema = {"company_name": "string", "query": "string", "max_results": "number"}
    output_schema = {
        "search_available": "boolean",
        "candidate_urls": "string[]",
        "discovered_urls": "WebSourceRecord[]",
    }

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        target_urls = agent_input.payload.get("urls", [])
        if not isinstance(target_urls, list):
            target_urls = []
        candidate_urls = [
            url.strip()
            for url in target_urls
            if isinstance(url, str)
            and urlparse(url.strip()).scheme in ("http", "https")
            and urlparse(url.strip()).netloc
        ]
        raw_query = agent_input.payload.get("query")
        query = raw_query.strip() if isinstance(raw_query, str) else ""
        if not query:
            raw_company_name = agent_input.payload.get("company_name")
            company_name = raw_company_name.strip() if isinstance(raw_company_name, str) else ""
            if not company_name:
                company = db.session.get(Company, agent_input.company_id)
                company_name = company.name if company else ""
            if not company_name:
                raise ValueError("A company_name or search query is required for public web search")
            query = f"{company_name} sustainability report ESG disclosure"

        raw_max_results = agent_input.payload.get("max_results", 5)
        try:
            max_results = int(raw_max_results)
        except (TypeError, ValueError) as exc:
            raise ValueError("max_results must be an integer from 1 to 20") from exc
        if not 1 <= max_results <= 20:
            raise ValueError("max_results must be an integer from 1 to 20")

        timeout = max(1, int(os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", "5")))
        api_key = os.getenv("TAVILY_API_KEY", "").strip()
        if api_key:
            response = requests.post(
                TAVILY_SEARCH_URL,
                json={
                    "api_key": api_key,
                    "query": query,
                    "search_depth": "basic",
                    "max_results": max_results,
                    "include_answer": False,
                    "include_raw_content": False,
                },
                timeout=timeout,
            )
            response.raise_for_status()
            response_data = response.json()
            if not isinstance(response_data, dict):
                raise ValueError("Tavily returned an invalid response payload")
            search_results = response_data.get("results", [])
            if not isinstance(search_results, list):
                raise ValueError("Tavily returned an invalid results payload")
            provider = "tavily"
        else:
            provider = "duckduckgo"
            try:
                search_results = _search_duckduckgo(query, max_results, timeout)
            except (PublicSearchUnavailableError, requests.RequestException) as exc:
                if not candidate_urls and not agent_input.payload.get("allow_unavailable"):
                    raise RuntimeError(
                        f"Public web search is unavailable: {exc}. "
                        "Configure TAVILY_API_KEY or supply public source URLs."
                    ) from exc
                return {
                    "summary": (
                        f"Public search unavailable ({exc}); proceeding with "
                        f"{len(candidate_urls)} supplied URL(s)"
                        if candidate_urls
                        else "Public web search unavailable; continuing 12-agent pipeline with local company documents and evidence"
                    ),
                    "search_available": False,
                    "search_provider": provider,
                    "query": query,
                    "candidate_urls": candidate_urls,
                    "discovered_urls": [],
                    "search_error": str(exc),
                }

        retrieved_at = datetime.now(UTC).isoformat()
        discovered_urls: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for result in search_results:
            if not isinstance(result, dict):
                continue
            result_url = result.get("url")
            if not isinstance(result_url, str):
                continue
            parsed_url = urlparse(result_url.strip())
            if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
                continue
            normalized_url = parsed_url.geturl()
            if normalized_url in seen_urls:
                continue
            seen_urls.add(normalized_url)
            title = result.get("title")
            content = result.get("content")
            score = result.get("score")
            discovered_urls.append(
                {
                    "url": normalized_url,
                    "title": title if isinstance(title, str) else "",
                    "snippet": (
                        content[:1500]
                        if isinstance(content, str)
                        else str(result.get("snippet", ""))[:1500]
                    ),
                    "score": float(score) if isinstance(score, int | float) else None,
                    "provider": provider,
                    "retrieved_at": retrieved_at,
                }
            )

        return {
            "summary": f"{provider} returned {len(discovered_urls)} public search result(s)",
            "search_available": True,
            "search_provider": provider,
            "query": query,
            "candidate_urls": candidate_urls,
            "discovered_urls": discovered_urls,
            "retrieved_at": retrieved_at,
        }
