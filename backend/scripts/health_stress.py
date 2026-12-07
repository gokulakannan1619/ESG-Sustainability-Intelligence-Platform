from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import ProxyHandler, build_opener

_LOCAL_OPENER = build_opener(ProxyHandler({}))


def _probe(url: str) -> tuple[int | None, float, str | None]:
    started = time.perf_counter()
    try:
        with _LOCAL_OPENER.open(url, timeout=10) as response:
            response.read()
            return response.status, (time.perf_counter() - started) * 1000, None
    except HTTPError as exc:
        return exc.code, (time.perf_counter() - started) * 1000, str(exc)
    except (TimeoutError, URLError, OSError) as exc:
        return None, (time.perf_counter() - started) * 1000, str(exc)


def _percentile(samples: list[float], percentile: int) -> float | None:
    if not samples:
        return None
    ordered = sorted(samples)
    index = max(0, math.ceil(percentile * len(ordered) / 100) - 1)
    return round(ordered[index], 2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run bounded local API health probes.")
    parser.add_argument("--url", default="http://127.0.0.1:5001/api/v1/health")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()

    parsed_url = urlparse(args.url)
    if parsed_url.scheme != "http" or parsed_url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        parser.error("--url must target a local HTTP server")
    if not 1 <= args.requests <= 1000:
        parser.error("--requests must be between 1 and 1000")
    if not 1 <= args.workers <= 50:
        parser.error("--workers must be between 1 and 50")

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        results = list(executor.map(lambda _: _probe(args.url), range(args.requests)))
    elapsed_seconds = time.perf_counter() - started

    statuses: dict[str, int] = {}
    errors = 0
    latencies = []
    for status, latency_ms, error in results:
        latencies.append(latency_ms)
        statuses[str(status) if status is not None else "connection_error"] = (
            statuses.get(str(status) if status is not None else "connection_error", 0) + 1
        )
        errors += error is not None or status is None or status >= 400

    report = {
        "url": args.url,
        "requests": args.requests,
        "workers": args.workers,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "requests_per_second": round(args.requests / elapsed_seconds, 2) if elapsed_seconds else 0,
        "http_status_counts": statuses,
        "errors": errors,
        "latency_ms": {
            "median": round(statistics.median(latencies), 2) if latencies else None,
            "p95": _percentile(latencies, 95),
            "max": round(max(latencies), 2) if latencies else None,
        },
    }
    print(json.dumps(report, indent=2))
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
