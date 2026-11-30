from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_liveness(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readiness_ok_when_bucket_configured(client):
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ready"
    assert body["checks"]["s3_bucket_configured"] is True
    assert body["checks"]["knowledge_base_configured"] is False


def test_readiness_503_without_bucket(tmp_path):
    settings = Settings(_env_file=None, s3_bucket="", database_path=str(tmp_path / "x.db"))
    with TestClient(create_app(settings)) as c:
        r = c.get("/api/v1/health/ready")
    assert r.status_code == 503
    assert r.json()["status"] == "not_ready"
