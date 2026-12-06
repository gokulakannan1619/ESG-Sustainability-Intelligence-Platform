from __future__ import annotations

from sqlalchemy import inspect

from app import create_app
from app.exceptions.handlers import NotFoundError
from app.extensions import db
from app.models import Company, Facility, Role, User, UserRole

EXPECTED_TABLES = {
    "users",
    "roles",
    "user_roles",
    "companies",
    "facilities",
    "documents",
    "document_chunks",
    "extracted_metrics",
    "evidence",
    "questionnaires",
    "questions",
    "answers",
    "agents",
    "agent_tools",
    "workflow_runs",
    "agent_logs",
    "calculations",
    "emission_factors",
    "compliance_frameworks",
    "framework_requirements",
    "compliance_results",
    "conflicts",
    "approvals",
    "audit_logs",
    "reports",
}


def make_test_app():
    return create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
        }
    )


def test_all_25_tables_created_and_relational_persistence():
    app = make_test_app()
    with app.app_context():
        db.create_all()
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
        assert len(EXPECTED_TABLES) == 25

        company = Company(
            name="Apex Industrial Corp",
            industry="Manufacturing",
            location="Pune, India",
            reporting_period="FY 2025",
            frameworks_json=["BRSR", "GRI"],
        )
        db.session.add(company)
        db.session.flush()

        facility = Facility(
            company_id=company.id,
            name="Plant A",
            location="Pune",
            facility_type="Manufacturing Plant",
            reporting_boundary="Operational Control",
        )
        role = Role(name="Administrator", description="Full access")
        user = User(
            full_name="Test Admin",
            email="admin@local.test",
            password_hash="hashed-password",
        )
        db.session.add_all([facility, role, user])
        db.session.flush()

        db.session.add(UserRole(user_id=user.id, role_id=role.id, company_id=company.id))
        db.session.commit()

        assert len(company.facilities) == 1
        assert company.facilities[0].name == "Plant A"


def test_health_endpoint_and_centralized_exceptions():
    app = make_test_app()

    @app.get("/api/v1/test-not-found")
    def trigger_not_found():
        raise NotFoundError("Missing test item")

    with app.app_context():
        db.create_all()

    client = app.test_client()
    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200
    payload = health_resp.get_json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"

    err_resp = client.get("/api/v1/test-not-found")
    assert err_resp.status_code == 404
    err_json = err_resp.get_json()
    assert err_json["error"] == "not_found"
    assert err_json["message"] == "Missing test item"
