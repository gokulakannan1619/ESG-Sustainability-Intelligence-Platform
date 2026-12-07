from __future__ import annotations

from typing import Any

from app.exceptions.handlers import NotFoundError
from app.extensions import db
from app.models.documents import ExtractedMetric
from app.models.esg_governance import Calculation
from app.models.identity import Company, Facility
from app.schemas.companies import CompanyCreateRequest, CompanyUpdateRequest, FacilityCreateRequest


def serialize_company(company: Company) -> dict[str, Any]:
    return {
        "id": company.id,
        "name": company.name,
        "industry": company.industry,
        "location": company.location,
        "reporting_period": company.reporting_period,
        "frameworks": company.frameworks_json,
        "description": company.description,
        "created_at": company.created_at.isoformat(),
    }


def serialize_facility(facility: Facility) -> dict[str, Any]:
    metrics = (
        db.session.query(ExtractedMetric)
        .filter_by(facility_id=facility.id)
        .order_by(ExtractedMetric.created_at.desc())
        .all()
    )
    energy_mwh: float | None = None
    water_m3: float | None = None
    for m in metrics:
        name_l = m.metric_name.lower()
        unit_l = m.normalized_unit.lower()
        if energy_mwh is None and ("electric" in name_l or "energy" in name_l) and unit_l == "mwh":
            energy_mwh = round(float(m.normalized_value), 2)
        if water_m3 is None and "water" in name_l and unit_l in {"m3", "kl"}:
            water_m3 = round(float(m.normalized_value), 2)

    calcs = db.session.query(Calculation).filter_by(facility_id=facility.id).all()
    emissions_tco2e: float | None = None
    if calcs:
        emissions_tco2e = round(sum(float(c.result_tco2e) for c in calcs), 2)
    else:
        scope_vals = [
            float(m.normalized_value)
            for m in metrics
            if "scope 1" in m.metric_name.lower() or "scope 2" in m.metric_name.lower()
        ]
        if scope_vals:
            emissions_tco2e = round(sum(scope_vals), 2)

    return {
        "id": facility.id,
        "company_id": facility.company_id,
        "name": facility.name,
        "location": facility.location,
        "facility_type": facility.facility_type,
        "production_info": facility.production_info or "",
        "reporting_boundary": facility.reporting_boundary,
        "energy_mwh": energy_mwh,
        "water_m3": water_m3,
        "emissions_tco2e": emissions_tco2e,
    }


def list_companies() -> list[dict[str, Any]]:
    companies = db.session.query(Company).order_by(Company.created_at.desc()).all()
    return [serialize_company(c) for c in companies]


def create_company(payload: CompanyCreateRequest) -> dict[str, Any]:
    company = Company(
        name=payload.name.strip(),
        industry=payload.industry.strip(),
        location=payload.location.strip(),
        reporting_period=payload.reporting_period.strip(),
        frameworks_json=payload.frameworks,
        description=payload.description,
    )
    db.session.add(company)
    db.session.commit()
    return serialize_company(company)


def update_company(company_id: str, payload: CompanyUpdateRequest) -> dict[str, Any]:
    company = db.session.get(Company, company_id)
    if not company:
        raise NotFoundError(f"Company {company_id} not found")
    if payload.name is not None:
        company.name = payload.name.strip()
    if payload.industry is not None:
        company.industry = payload.industry.strip()
    if payload.location is not None:
        company.location = payload.location.strip()
    if payload.reporting_period is not None:
        company.reporting_period = payload.reporting_period.strip()
    if payload.frameworks is not None:
        company.frameworks_json = payload.frameworks
    if payload.description is not None:
        company.description = payload.description
    db.session.commit()
    return serialize_company(company)


def list_facilities(company_id: str | None = None) -> list[dict[str, Any]]:
    query = db.session.query(Facility)
    if company_id:
        query = query.filter_by(company_id=company_id)
    facilities = query.order_by(Facility.created_at.desc()).all()
    return [serialize_facility(f) for f in facilities]


def create_facility(payload: FacilityCreateRequest) -> dict[str, Any]:
    company = db.session.get(Company, payload.company_id)
    if not company:
        raise NotFoundError(f"Company {payload.company_id} not found")
    facility = Facility(
        company_id=payload.company_id,
        name=payload.name.strip(),
        location=payload.location.strip(),
        facility_type=payload.facility_type.strip(),
        production_info=payload.production_info,
        reporting_boundary=payload.reporting_boundary.strip(),
    )
    db.session.add(facility)
    db.session.commit()
    return serialize_facility(facility)
