from __future__ import annotations

from pathlib import Path

from app import create_app
from app.extensions import db
from app.models.identity import Role, User, UserRole


def _dataset_app(tmp_path: Path):
    dataset_dir = tmp_path / "data"
    dataset_dir.mkdir()
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "DATASET_DIR": str(dataset_dir),
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "PROCESSED_DIR": str(tmp_path / "processed"),
            "REPORTS_DIR": str(tmp_path / "reports"),
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
        }
    )
    with app.app_context():
        db.create_all()
    return app, dataset_dir


def _admin_headers(client) -> dict[str, str]:
    csrf_token = client.get("/api/v1/auth/csrf").get_json()["csrf_token"]
    csrf_headers = {"X-CSRF-Token": csrf_token}
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Dataset Admin",
            "email": "dataset-admin@esg.local",
            "password": "StrongPassword123!",
        },
        headers=csrf_headers,
    )
    assert registered.status_code == 201
    with client.application.app_context():
        user = db.session.query(User).filter_by(email="dataset-admin@esg.local").one()
        admin_role = db.session.query(Role).filter_by(name="Administrator").one()
        db.session.query(UserRole).filter_by(user_id=user.id).delete()
        db.session.add(UserRole(user_id=user.id, role_id=admin_role.id))
        db.session.commit()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "dataset-admin@esg.local", "password": "StrongPassword123!"},
        headers=csrf_headers,
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.get_json()['access_token']}"}


def test_dataset_api_lists_pages_searches_and_refreshes_csv_files(tmp_path: Path):
    app, dataset_dir = _dataset_app(tmp_path)
    (dataset_dir / "energy.csv").write_text(
        "Datetime,Load_MW\n2025-01-01 00:00,10\n2025-01-01 01:00,20\n2025-01-01 02:00,30\n",
        encoding="utf-8",
    )
    (dataset_dir / "not-a-dataset.json").write_text("{}", encoding="utf-8")
    client = app.test_client()

    assert client.get("/api/v1/datasets").status_code == 401
    headers = _admin_headers(client)
    listing = client.get("/api/v1/datasets", headers=headers)
    dataset = listing.get_json()[0]
    assert dataset["filename"] == "energy.csv"
    assert dataset["row_count"] == 3
    assert dataset["columns"] == ["Datetime", "Load_MW"]

    first_page = client.get(
        "/api/v1/datasets/energy.csv/rows?page=1&page_size=2",
        headers=headers,
    )
    assert first_page.status_code == 200
    assert first_page.get_json()["total"] == 3
    assert [row["Load_MW"] for row in first_page.get_json()["items"]] == ["10", "20"]

    search = client.get(
        "/api/v1/datasets/energy.csv/rows?search=02%3A00",
        headers=headers,
    )
    assert search.get_json()["total"] == 1
    assert search.get_json()["items"][0]["Load_MW"] == "30"

    with (dataset_dir / "energy.csv").open("a", encoding="utf-8") as stream:
        stream.write("2025-01-01 03:00,40\n")
    refreshed = client.get("/api/v1/datasets", headers=headers)
    assert refreshed.get_json()[0]["row_count"] == 4


def test_dataset_api_rejects_invalid_pagination_and_path_traversal(tmp_path: Path):
    app, dataset_dir = _dataset_app(tmp_path)
    (dataset_dir / "energy.csv").write_text("time,value\nnow,1\n", encoding="utf-8")
    client = app.test_client()
    headers = _admin_headers(client)

    invalid_size = client.get(
        "/api/v1/datasets/energy.csv/rows?page_size=1000",
        headers=headers,
    )
    assert invalid_size.status_code == 400
    invalid_page = client.get(
        "/api/v1/datasets/energy.csv/rows?page=not-a-number",
        headers=headers,
    )
    assert invalid_page.status_code == 400
    missing_file = client.get(
        "/api/v1/datasets/..%2Fsecret.csv/rows",
        headers=headers,
    )
    assert missing_file.status_code == 404


def test_seed_indian_companies_is_idempotent(tmp_path: Path):
    from app.models.identity import Company, Facility
    from app.services.seed_service import seed_indian_companies

    app, _ = _dataset_app(tmp_path)
    with app.app_context():
        first = seed_indian_companies()
        assert first["companies_added"] == 10
        assert first["facilities_added"] == 11
        assert db.session.query(Company).count() == 10
        assert db.session.query(Facility).count() == 11

        second = seed_indian_companies()
        assert second["companies_added"] == 0
        assert second["facilities_added"] == 0


def test_indian_companies_csv_dataset_present():
    csv_path = Path(__file__).resolve().parents[2] / "data" / "indian_companies_esg_dataset.csv"
    assert csv_path.is_file()
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 51  # header + 10 Indian companies x 5 years
    assert "Tata Consultancy Services Limited" in lines[1]
