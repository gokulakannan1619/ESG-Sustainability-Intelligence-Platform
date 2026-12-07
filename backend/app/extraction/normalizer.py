from __future__ import annotations

import re
from dataclasses import dataclass

from app.extraction.extractors import ExtractedChunk

UNIT_CONVERSIONS: dict[str, tuple[str, float]] = {
    "kwh": ("MWh", 0.001),
    "mwh": ("MWh", 1.0),
    "gwh": ("MWh", 1000.0),
    "l": ("m3", 0.001),
    "liter": ("m3", 0.001),
    "liters": ("m3", 0.001),
    "litre": ("m3", 0.001),
    "litres": ("m3", 0.001),
    "kl": ("m3", 1.0),
    "m3": ("m3", 1.0),
    "kg": ("tonnes", 0.001),
    "t": ("tonnes", 1.0),
    "tonne": ("tonnes", 1.0),
    "tonnes": ("tonnes", 1.0),
    "kgco2e": ("tCO2e", 0.001),
    "tco2e": ("tCO2e", 1.0),
    "mtco2e": ("tCO2e", 1.0),
}

METRIC_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "Scope 1 Emissions",
        "Environmental",
        re.compile(r"scope\s*1[^0-9]{0,30}([\d,]+(?:\.\d+)?)\s*(tco2e|kgco2e|mtco2e)", re.I),
    ),
    (
        "Scope 2 Emissions",
        "Environmental",
        re.compile(r"scope\s*2[^0-9]{0,30}([\d,]+(?:\.\d+)?)\s*(tco2e|kgco2e|mtco2e)", re.I),
    ),
    (
        "Scope 3 Emissions",
        "Environmental",
        re.compile(r"scope\s*3[^0-9]{0,30}([\d,]+(?:\.\d+)?)\s*(tco2e|kgco2e|mtco2e)", re.I),
    ),
    (
        "Electricity Consumption",
        "Environmental",
        re.compile(
            r"(?:electricity|power|energy)[^0-9]{0,30}([\d,]+(?:\.\d+)?)\s*(kwh|mwh|gwh)", re.I
        ),
    ),
    (
        "Water Consumption",
        "Environmental",
        re.compile(r"water[^0-9]{0,30}([\d,]+(?:\.\d+)?)\s*(m3|kl|l)\b", re.I),
    ),
    (
        "Waste Generated",
        "Environmental",
        re.compile(r"waste[^0-9]{0,30}([\d,]+(?:\.\d+)?)\s*(tonnes|tonne|kg|t)\b", re.I),
    ),
    (
        "Refrigerant Top-up",
        "Environmental",
        re.compile(r"refrigerant[^:\n]{0,40}:\s*([\d,]+(?:\.\d+)?)\s*(kg|tonnes|tonne|t)\b", re.I),
    ),
    (
        "Diesel Fuel Consumption",
        "Environmental",
        re.compile(
            r"diesel\s*(?:fuel)?[^:\n]{0,40}:\s*([\d,]+(?:\.\d+)?)\s*(liters|litres|liter|litre|l|kl|m3)\b",
            re.I,
        ),
    ),
    (
        "Total Employees",
        "Social",
        re.compile(
            r"(?:employees|headcount|workforce)[^0-9]{0,25}([\d,]+)\s*(employees|staff|fte)?", re.I
        ),
    ),
    (
        "Workplace Safety LTIFR",
        "Social",
        re.compile(r"(?:ltifr|lost time injury)[^0-9]{0,25}([\d,]+(?:\.\d+)?)\s*(rate)?", re.I),
    ),
    (
        "Board Diversity",
        "Governance",
        re.compile(r"board\s+diversity[^0-9]{0,25}([\d,]+(?:\.\d+)?)\s*(%|percent)?", re.I),
    ),
]


@dataclass
class NormalizedMetricCandidate:
    category: str
    metric_name: str
    original_value: str
    normalized_value: float
    original_unit: str
    normalized_unit: str
    page_number: int | None
    paragraph_ref: str | None
    excel_sheet: str | None
    cell_ref: str | None
    extraction_method: str
    confidence: float | None


def normalize_unit_value(value: float, unit: str) -> tuple[float, str]:
    key = unit.strip().lower()
    if key in UNIT_CONVERSIONS:
        target_unit, factor = UNIT_CONVERSIONS[key]
        return round(value * factor, 6), target_unit
    return value, unit or "count"


def extract_metrics_from_chunks(chunks: list[ExtractedChunk]) -> list[NormalizedMetricCandidate]:
    """Deterministically extract and unit-normalize ESG metrics from chunks."""
    results: list[NormalizedMetricCandidate] = []
    for chunk in chunks:
        method = str(chunk.metadata.get("extraction_method", "text_pattern"))
        ocr_conf = chunk.metadata.get("ocr_confidence")
        base_conf = float(ocr_conf) if isinstance(ocr_conf, int | float) else 0.90

        for metric_name, category, pattern in METRIC_PATTERNS:
            for match in pattern.finditer(chunk.content):
                raw_num = match.group(1).replace(",", "")
                raw_unit = (match.group(2) or "count").strip()
                try:
                    numeric_val = float(raw_num)
                except ValueError:
                    continue

                norm_val, norm_unit = normalize_unit_value(numeric_val, raw_unit)
                results.append(
                    NormalizedMetricCandidate(
                        category=category,
                        metric_name=metric_name,
                        original_value=raw_num,
                        normalized_value=norm_val,
                        original_unit=raw_unit,
                        normalized_unit=norm_unit,
                        page_number=chunk.page_number,
                        paragraph_ref=chunk.paragraph_ref,
                        excel_sheet=chunk.excel_sheet,
                        cell_ref=chunk.cell_ref,
                        extraction_method=method,
                        confidence=base_conf,
                    )
                )
    return results
