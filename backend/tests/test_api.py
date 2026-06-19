from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_races_not_found():
    res = client.get("/api/races/99999")
    assert res.status_code == 200  # TODO: 404に変更予定


def test_predict_not_implemented():
    res = client.post("/api/predictions/", json={"race_id": "test123"})
    assert res.status_code == 501
