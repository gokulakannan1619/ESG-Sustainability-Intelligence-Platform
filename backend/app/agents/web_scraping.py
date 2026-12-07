from __future__ import annotations

import ipaddress
import os
import socket
import threading
import time
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import fitz
import requests
from bs4 import BeautifulSoup, Tag

from app.agents.base import AgentInput, BaseAgent

_host_lock = threading.Lock()
_host_next_request_at: dict[str, float] = {}
MAX_TEXT_BLOCKS_PER_PAGE = 1000


def _is_next_link(value: str | None) -> bool:
    return isinstance(value, str) and "next" in value.lower()


def _is_next_label(value: str | None) -> bool:
    return isinstance(value, str) and "next" in value.lower()


def _is_next_text(link: Tag) -> bool:
    return link.get_text(" ", strip=True).lower() in {"next", "next page", "older"}


def _validate_public_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only http/https URLs are permitted")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not permitted")

    try:
        addresses = {ipaddress.ip_address(parsed.hostname)}
    except ValueError:
        try:
            addresses = {
                ipaddress.ip_address(result[4][0])
                for result in socket.getaddrinfo(
                    parsed.hostname,
                    parsed.port or (443 if parsed.scheme == "https" else 80),
                    type=socket.SOCK_STREAM,
                )
            }
        except (OSError, ValueError) as exc:
            raise ValueError("The source hostname could not be resolved") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Only URLs resolving to public IP addresses are permitted")
    return parsed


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

        user_agent = os.getenv("WEB_SCRAPE_USER_AGENT", "ESGIntelligenceAI/1.0")
        timeout = max(1, int(os.getenv("WEB_REQUEST_TIMEOUT_SECONDS", "5")))
        min_interval = max(0.0, float(os.getenv("WEB_SCRAPE_MIN_INTERVAL_SECONDS", "1")))
        raw_max_pages = agent_input.payload.get("max_pages", 1)
        if isinstance(raw_max_pages, bool):
            raise ValueError("max_pages must be an integer from 1 to 5")
        try:
            max_pages = int(raw_max_pages)
        except (TypeError, ValueError) as exc:
            raise ValueError("max_pages must be an integer from 1 to 5") from exc
        if not 1 <= max_pages <= 5:
            raise ValueError("max_pages must be an integer from 1 to 5")

        pages: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        next_url: str | None = url
        origin = _validate_public_url(url)
        for _ in range(max_pages):
            if not next_url or next_url in seen_urls:
                break
            parsed = _validate_public_url(next_url)
            if parsed.scheme != origin.scheme or parsed.netloc.lower() != origin.netloc.lower():
                break
            seen_urls.add(next_url)

            robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
            _wait_for_host(parsed.netloc.lower(), min_interval)
            robots_response = requests.get(
                robots_url,
                headers={"User-Agent": user_agent},
                timeout=timeout,
                allow_redirects=False,
            )
            if 300 <= robots_response.status_code < 400:
                raise ValueError("Redirects from robots.txt are not followed")
            rp = RobotFileParser()
            rp.set_url(robots_url)
            if robots_response.status_code == 404:
                crawl_delay = None
            else:
                if robots_response.status_code in (401, 403):
                    raise PermissionError(f"robots.txt access is denied for {next_url}")
                robots_response.raise_for_status()
                rp.parse(robots_response.text.splitlines())
                if not rp.can_fetch(user_agent, next_url):
                    raise PermissionError(f"robots.txt disallows scraping {next_url}")
                crawl_delay = rp.crawl_delay(user_agent)

            _wait_for_host(parsed.netloc.lower(), max(min_interval, float(crawl_delay or 0)))
            resp = requests.get(
                next_url,
                headers={"User-Agent": user_agent},
                timeout=timeout,
                allow_redirects=False,
            )
            if 300 <= resp.status_code < 400:
                raise ValueError("Page redirects are not followed")
            resp.raise_for_status()
            content_type = str(getattr(resp, "headers", {}).get("Content-Type", "")).lower()
            raw_bytes = getattr(resp, "content", b"")
            is_pdf = (
                "application/pdf" in content_type
                or next_url.lower().split("?", 1)[0].endswith(".pdf")
                or (isinstance(raw_bytes, bytes) and raw_bytes[:5] == b"%PDF-")
            )
            discovered_next: str | None = None
            if is_pdf and isinstance(raw_bytes, bytes) and raw_bytes:
                all_blocks = []
                with fitz.open(stream=raw_bytes, filetype="pdf") as pdf_doc:
                    for page in pdf_doc:
                        page_text = page.get_text("text") or ""
                        for para in page_text.split("\n\n"):
                            cleaned = " ".join(para.split()).strip()
                            if cleaned:
                                all_blocks.append(cleaned)
            elif any(
                t in content_type
                for t in (
                    "image/",
                    "audio/",
                    "video/",
                    "application/octet-stream",
                    "application/zip",
                )
            ):
                all_blocks = []
            else:
                soup = BeautifulSoup(resp.text, "html.parser")
                next_link = soup.find("a", rel=_is_next_link)
                if not isinstance(next_link, Tag):
                    next_link = soup.find(
                        "a",
                        attrs={"aria-label": _is_next_label},
                    )
                if not isinstance(next_link, Tag):
                    next_link = next(
                        (
                            link
                            for link in soup.find_all("a", href=True)
                            if isinstance(link, Tag) and _is_next_text(link)
                        ),
                        None,
                    )
                href = next_link.get("href") if isinstance(next_link, Tag) else None
                discovered_next = (
                    urljoin(next_url, href) if isinstance(href, str) and href else None
                )
                for element in soup(["script", "style", "nav", "header", "footer", "noscript"]):
                    element.decompose()
                content_root = soup.find(["main", "article"]) or soup.body or soup
                if not isinstance(content_root, Tag):
                    content_root = soup
                all_blocks = [
                    node.get_text(" ", strip=True)
                    for node in content_root.find_all(["p", "h1", "h2", "li"])
                    if node.get_text(strip=True)
                ]
            pages.append(
                {
                    "url": next_url,
                    "text_blocks": all_blocks[:MAX_TEXT_BLOCKS_PER_PAGE],
                    "blocks_found": len(all_blocks),
                    "blocks_truncated": len(all_blocks) > MAX_TEXT_BLOCKS_PER_PAGE,
                }
            )
            next_url = discovered_next

        blocks = [block for page in pages for block in page["text_blocks"]]
        return {
            "summary": f"Extracted {len(blocks)} text blocks from {url}",
            "url": url,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "text_blocks": blocks,
            "pages": pages,
            "rendering_mode": "static_html",
        }
