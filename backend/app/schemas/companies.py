from __future__ import annotations

from pydantic import BaseModel, Field


class CompanyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    industry: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=200)
    reporting_period: str = Field(min_length=2, max_length=50)
    frameworks: list[str] = Field(min_length=1)
    description: str | None = None


class CompanyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, min_length=2, max_length=120)
    location: str | None = Field(default=None, min_length=2, max_length=200)
    reporting_period: str | None = Field(default=None, min_length=2, max_length=50)
    frameworks: list[str] | None = None
    description: str | None = None


class FacilityCreateRequest(BaseModel):
    company_id: str = Field(min_length=1, max_length=36)
    name: str = Field(min_length=2, max_length=200)
    location: str = Field(min_length=2, max_length=200)
    facility_type: str = Field(min_length=2, max_length=100)
    production_info: str | None = None
    reporting_boundary: str = Field(min_length=2, max_length=120)
