"""API tests with a fake LLM (need: pip install -r requirements-dev.txt)."""
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


class FakeLLM:
    def chat(self, messages, **kw):
        return '{"questions":[{"type":"direct","q":"How often is fat tested?","expected":"Section 4.2"}]}' \
            if kw.get("json_mode") else "Fat is tested at every delivery [1]."


@pytest.fixture()
def client(tmp_path):
    from pathlib import Path
    sample = Path(__file__).resolve().parent.parent / "data" / "sample"
    s = Settings(data_dir=tmp_path, groq_api_key="x")
    (tmp_path / "sample").symlink_to(sample)
    return TestClient(create_app(s, FakeLLM()))


def test_health(client):
    assert client.get("/api/health").json()["documents"] == 5


def test_ask(client):
    r = client.post("/api/ask", json={"question": "How often is milk fat tested?"}).json()
    assert r["citations"]["ok"] and r["sources"]


def test_ask_validation(client):
    assert client.post("/api/ask", json={"question": "a"}).status_code == 422


def test_upload_and_delete(client):
    r = client.post("/api/documents", files=[("files", ("x.txt", b"Section 1 Rule\nSome rule text that is long enough to chunk.", "text/plain"))])
    doc = next(d for d in r.json() if d["name"] == "x.txt")
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 200


def test_bad_upload(client):
    r = client.post("/api/documents", files=[("files", ("x.exe", b"zz", "application/octet-stream"))])
    assert r.status_code == 422
