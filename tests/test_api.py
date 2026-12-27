from fastapi.testclient import TestClient

from app.main import create_app


def test_demo_api_and_project_detail(tmp_path):
    app = create_app(tmp_path / "test.db", seed_demo=True)
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        dashboard = client.get("/api/dashboard")
        assert dashboard.status_code == 200
        payload = dashboard.json()
        assert payload["kpis"]["active_projects"] == 6
        assert len(payload["projects"]) == 6
        assert payload["data_quality"]["counts"]["tasks"] == 14

        detail = client.get("/api/projects/P-1001")
        assert detail.status_code == 200
        assert detail.json()["project"]["project_id"] == "P-1001"
        assert len(detail.json()["tasks"]) > 0

        missing = client.get("/api/projects/NOT-FOUND")
        assert missing.status_code == 404


def test_invalid_import_returns_400(tmp_path):
    app = create_app(tmp_path / "test.db", seed_demo=True)
    with TestClient(app) as client:
        response = client.post("/api/import/projects", files={"file": ("bad.csv", b"id,name\n1,test\n", "text/csv")})
        assert response.status_code == 400
        assert "Missing required columns" in response.json()["detail"]
