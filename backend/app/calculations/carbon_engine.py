from __future__ import annotations

from datetime import date
from math import isfinite
from typing import Any

from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.esg_governance import Calculation, EmissionFactor
from app.models.identity import Company, Facility

UNIT_CONVERSION_FACTORS: dict[tuple[str, str], float] = {
    ("kwh", "mwh"): 0.001,
    ("mwh", "kwh"): 1000.0,
    ("gwh", "mwh"): 1000.0,
    ("l", "kl"): 0.001,
    ("kl", "l"): 1000.0,
    ("kg", "tonne"): 0.001,
    ("tonne", "kg"): 1000.0,
    ("tonnes", "tonne"): 1.0,
}

DEFAULT_EMISSION_FACTORS = [
    {
        "name": "Natural Gas Combustion (Stationary)",
        "scope": "Scope 1",
        "category": "Stationary Combustion",
        "factor_value": 0.18293,
        "factor_unit": "tCO2e/MWh",
        "activity_unit": "MWh",
        "geography": "Global",
        "reporting_period": "2024",
        "source": "DEFRA GHG Conversion Factors",
        "version": "2024.1",
        "effective_from": date(2024, 1, 1),
    },
    {
        "name": "Diesel Fuel (Mobile/Generator)",
        "scope": "Scope 1",
        "category": "Mobile Combustion",
        "factor_value": 0.00268,
        "factor_unit": "tCO2e/L",
        "activity_unit": "L",
        "geography": "Global",
        "reporting_period": "2024",
        "source": "DEFRA GHG Conversion Factors",
        "version": "2024.1",
        "effective_from": date(2024, 1, 1),
    },
    {
        "name": "Grid Electricity (India CEA Weighted Average)",
        "scope": "Scope 2",
        "category": "Purchased Electricity Location-Based",
        "factor_value": 0.716,
        "factor_unit": "tCO2e/MWh",
        "activity_unit": "MWh",
        "geography": "India",
        "reporting_period": "2024",
        "source": "CEA CO2 Baseline Database",
        "version": "v19.0",
        "effective_from": date(2024, 1, 1),
    },
    {
        "name": "Grid Electricity (US EPA eGRID National Average)",
        "scope": "Scope 2",
        "category": "Purchased Electricity Location-Based",
        "factor_value": 0.371,
        "factor_unit": "tCO2e/MWh",
        "activity_unit": "MWh",
        "geography": "United States",
        "reporting_period": "2024",
        "source": "US EPA eGRID",
        "version": "2024",
        "effective_from": date(2024, 1, 1),
    },
    {
        "name": "Business Air Travel (Short/Medium Haul)",
        "scope": "Scope 3",
        "category": "Category 6: Business Travel",
        "factor_value": 0.000156,
        "factor_unit": "tCO2e/pkm",
        "activity_unit": "pkm",
        "geography": "Global",
        "reporting_period": "2024",
        "source": "DEFRA GHG Conversion Factors",
        "version": "2024.1",
        "effective_from": date(2024, 1, 1),
    },
]


def ensure_default_emission_factors() -> None:
    if db.session.query(EmissionFactor).count() > 0:
        return
    for item in DEFAULT_EMISSION_FACTORS:
        db.session.add(EmissionFactor(**item))
    db.session.commit()


def convert_activity_unit(value: float, from_unit: str, to_unit: str) -> float:
    f_u = from_unit.strip().lower()
    t_u = to_unit.strip().lower()
    if f_u == t_u:
        return value
    multiplier = UNIT_CONVERSION_FACTORS.get((f_u, t_u))
    if multiplier is None:
        raise AppError(
            f"Incompatible activity unit '{from_unit}' for factor expecting '{to_unit}'",
            status_code=400,
        )
    return value * multiplier


def compute_emissions_deterministic(
    activity_data: float,
    activity_unit: str,
    factor_value: float,
    factor_activity_unit: str,
) -> tuple[float, float]:
    """Deterministic formula: Emissions (tCO2e) = Converted Activity Data * Emission Factor."""
    if not isfinite(activity_data) or activity_data < 0:
        raise AppError("Activity data must be a finite, non-negative number", status_code=400)
    if not isfinite(factor_value) or factor_value < 0:
        raise AppError("Emission factor must be a finite, non-negative number", status_code=400)
    converted_activity = convert_activity_unit(activity_data, activity_unit, factor_activity_unit)
    result = round(converted_activity * factor_value, 6)
    return converted_activity, result


def list_emission_factors() -> list[dict[str, Any]]:
    ensure_default_emission_factors()
    rows = db.session.query(EmissionFactor).order_by(EmissionFactor.scope.asc()).all()
    return [
        {
            "id": f.id,
            "name": f.name,
            "scope": f.scope,
            "category": f.category,
            "factor_value": f.factor_value,
            "factor_unit": f.factor_unit,
            "activity_unit": f.activity_unit,
            "geography": f.geography,
            "source": f.source,
            "version": f.version,
            "effective_from": f.effective_from.isoformat(),
            "effective_to": f.effective_to.isoformat() if f.effective_to else None,
        }
        for f in rows
    ]


def run_carbon_calculation(
    company_id: str,
    scope: str,
    category: str,
    activity_data: float,
    activity_unit: str,
    emission_factor_id: str,
    reporting_year: int,
    facility_id: str | None = None,
) -> dict[str, Any]:
    if not db.session.get(Company, company_id):
        raise NotFoundError(f"Company {company_id} not found")
    valid_scopes = {
        "Scope 1",
        "Scope 2 Location-Based",
        "Scope 2 Market-Based",
        "Scope 3",
    }
    if scope not in valid_scopes:
        raise AppError(f"Unsupported emissions scope: {scope}", status_code=400)
    if reporting_year < 1 or reporting_year > 9999:
        raise AppError("Reporting year must be between 1 and 9999", status_code=400)
    factor = db.session.get(EmissionFactor, emission_factor_id)
    if not factor:
        raise NotFoundError(f"Emission factor {emission_factor_id} not found")

    factor_scope = "Scope 2" if scope.startswith("Scope 2 ") else scope
    if factor.scope != factor_scope:
        raise AppError(
            f"Emission factor scope {factor.scope} does not match calculation scope {scope}",
            status_code=400,
        )
    if scope.startswith("Scope 2"):
        factor_method = f"{factor.name} {factor.category}".casefold()
        is_market_based = "market-based" in factor_method
        if (scope == "Scope 2 Market-Based") != is_market_based:
            raise AppError(
                f"No matching {scope} emission factor is configured",
                status_code=400,
            )

    period_start = date(reporting_year, 1, 1)
    period_end = date(reporting_year, 12, 31)
    if factor.effective_from > period_end or (
        factor.effective_to is not None and factor.effective_to < period_start
    ):
        raise AppError(
            f"Emission factor {factor.version} is not effective for reporting year "
            f"{reporting_year}",
            status_code=400,
        )

    if facility_id:
        facility = db.session.get(Facility, facility_id)
        if not facility or facility.company_id != company_id:
            raise AppError("Facility does not belong to the selected company", status_code=400)

    converted_activity, result_tco2e = compute_emissions_deterministic(
        activity_data=activity_data,
        activity_unit=activity_unit,
        factor_value=factor.factor_value,
        factor_activity_unit=factor.activity_unit,
    )

    calc = Calculation(
        company_id=company_id,
        facility_id=facility_id or None,
        emission_factor_id=factor.id,
        scope=scope,
        category=category,
        activity_data=activity_data,
        activity_unit=activity_unit,
        factor_value_snapshot=factor.factor_value,
        factor_source=factor.source,
        factor_version=factor.version,
        reporting_year=reporting_year,
        result_tco2e=result_tco2e,
        result_unit="tCO2e",
        lineage_json={
            "formula": "Emissions = Converted_Activity_Data * Emission_Factor",
            "converted_activity": converted_activity,
            "converted_unit": factor.activity_unit,
            "factor_unit": factor.factor_unit,
        },
    )
    db.session.add(calc)
    db.session.commit()
    return serialize_calculation(calc)


def serialize_calculation(calc: Calculation) -> dict[str, Any]:
    return {
        "id": calc.id,
        "company_id": calc.company_id,
        "facility_id": calc.facility_id,
        "scope": calc.scope,
        "category": calc.category,
        "activity_data": calc.activity_data,
        "activity_unit": calc.activity_unit,
        "emission_factor_id": calc.emission_factor_id,
        "emission_factor_value": calc.factor_value_snapshot,
        "factor_source": calc.factor_source,
        "factor_version": calc.factor_version,
        "reporting_year": calc.reporting_year,
        "result_tco2e": calc.result_tco2e,
        "result_unit": calc.result_unit,
        "created_at": calc.created_at.isoformat(),
    }


def list_calculations(company_id: str | None = None) -> list[dict[str, Any]]:
    q = db.session.query(Calculation)
    if company_id:
        q = q.filter_by(company_id=company_id)
    rows = q.order_by(Calculation.created_at.desc()).all()
    return [serialize_calculation(c) for c in rows]
