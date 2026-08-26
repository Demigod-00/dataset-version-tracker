from io import BytesIO
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert "Dataset Version Tracker" in r.text

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

def test_list_datasets():
    r = client.get("/api/datasets")
    assert r.status_code == 200
    assert isinstance(r.json(), list)

def test_upload_and_metadata():
    csv = b"id,name,age\n1,Aarav,21\n2,Meera,\n"
    r = client.post("/api/datasets", files={"file": ("test_api.csv", BytesIO(csv), "text/csv")})
    assert r.status_code == 201
    body = r.json()
    assert body["version"] >= 1
    assert body["sha256"]
    assert body["rows"] == 2
