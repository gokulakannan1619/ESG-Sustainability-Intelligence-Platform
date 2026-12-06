from __future__ import annotations

import csv
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from app.exceptions.handlers import AppError, NotFoundError

T = TypeVar("T")
_row_count_cache: dict[str, tuple[int, int, int]] = {}


def _read_csv(path: Path, read: Callable[[Iterator[list[str]]], T]) -> T:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with path.open("r", encoding=encoding, newline="") as stream:
                return read(csv.reader(stream))
        except UnicodeDecodeError:
            continue
        except csv.Error as exc:
            raise AppError(f"Unable to parse CSV file '{path.name}'", status_code=422) from exc
    raise AppError(f"Unable to decode CSV file '{path.name}'", status_code=422)


def _headers(reader: Iterator[list[str]], filename: str) -> list[str]:
    raw_headers = next(reader, None)
    if not raw_headers or not any(header.strip() for header in raw_headers):
        raise AppError(f"CSV file '{filename}' is empty or has no header row", status_code=422)

    headers: list[str] = []
    seen: set[str] = set()
    for index, raw_header in enumerate(raw_headers):
        base = raw_header.strip() or f"Column {index + 1}"
        header = base
        suffix = 2
        while header in seen:
            header = f"{base} ({suffix})"
            suffix += 1
        headers.append(header)
        seen.add(header)
    return headers


def _dataset_path(dataset_dir: str, dataset_id: str) -> Path:
    root = Path(dataset_dir).resolve()
    if Path(dataset_id).name != dataset_id or not dataset_id.lower().endswith(".csv"):
        raise NotFoundError(f"CSV dataset '{dataset_id}' was not found")
    path = (root / dataset_id).resolve()
    if path.parent != root or not path.is_file():
        raise NotFoundError(f"CSV dataset '{dataset_id}' was not found")
    return path


def _metadata(path: Path) -> dict[str, object]:
    stat = path.stat()
    cache_key = str(path.resolve())
    signature = (stat.st_mtime_ns, stat.st_size)
    cached = _row_count_cache.get(cache_key)
    if cached and cached[:2] == signature:
        row_count = cached[2]
    else:

        def count_records(reader: Iterator[list[str]]) -> int:
            _headers(reader, path.name)
            return sum(1 for _ in reader)

        row_count = _read_csv(path, count_records)
        _row_count_cache[cache_key] = (*signature, row_count)

    columns = _read_csv(path, lambda reader: _headers(reader, path.name))
    return {
        "id": path.name,
        "filename": path.name,
        "row_count": row_count,
        "columns": columns,
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
    }


def list_datasets(dataset_dir: str) -> list[dict[str, object]]:
    root = Path(dataset_dir).resolve()
    if not root.is_dir():
        raise AppError("CSV dataset directory is unavailable", status_code=503)
    files = sorted(
        (
            path
            for path in root.iterdir()
            if path.is_file() and path.suffix.lower() == ".csv" and path.resolve().parent == root
        ),
        key=lambda path: path.name.casefold(),
    )
    return [_metadata(path) for path in files]


def get_dataset_rows(
    dataset_dir: str,
    dataset_id: str,
    page: int,
    page_size: int,
    search: str = "",
) -> dict[str, object]:
    path = _dataset_path(dataset_dir, dataset_id)
    metadata = _metadata(path)
    offset = (page - 1) * page_size
    normalized_search = search.casefold().strip()

    def read_page(reader: Iterator[list[str]]) -> tuple[list[str], list[dict[str, str]], int]:
        columns = _headers(reader, path.name)
        items: list[dict[str, str]] = []
        total = 0
        for values in reader:
            record = {
                column: values[index] if index < len(values) else ""
                for index, column in enumerate(columns)
            }
            if normalized_search and normalized_search not in " ".join(values).casefold():
                continue
            if offset <= total < offset + page_size:
                items.append(record)
            total += 1
            if not normalized_search and len(items) == page_size:
                break
        return columns, items, total

    columns, items, scanned_total = _read_csv(path, read_page)
    cached_row_count = metadata["row_count"]
    if not isinstance(cached_row_count, int):
        raise RuntimeError(f"Cached row count for {dataset_id} is invalid")
    total = scanned_total if normalized_search else cached_row_count
    return {
        "dataset_id": dataset_id,
        "columns": columns,
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "modified_at": metadata["modified_at"],
    }
