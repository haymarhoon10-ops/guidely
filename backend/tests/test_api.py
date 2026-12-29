import os
import pytest
from fastapi.testclient import TestClient

os.environ["AI_PROVIDER"] = "local"

from backend.main import app
from backend.services.metrics import metrics_service


@pytest.fixture(autouse=True)
def reset_environment(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "local")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    yield


def test_health_and_reindex():
    with TestClient(app) as client:
        reindex = client.post("/api/documents/reindex?force=true")
        assert reindex.status_code == 200
        data = reindex.json()
        assert data["total_documents"] >= 6
        assert data["total_chunks"] >= 6

        second_run = client.post("/api/documents/reindex?force=false")
        assert second_run.status_code == 200
        second_data = second_run.json()
        assert second_data["files_indexed"] == 0
        assert second_data["files_skipped"] >= 6
        assert second_data["new_embeddings"] == 0

        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"


def test_upload_edit_and_delete_document():
    with TestClient(app) as client:
        files = {"file": ("test-handbook.txt", b"Guidely uses Python and React for internal tools.", "text/plain")}
        resp = client.post("/api/documents/upload", files=files, data={"category": "Guide", "tags": "tools,stack"})
        assert resp.status_code == 200
        doc_id = resp.json()["document"]["doc_id"]

        detail = client.get(f"/api/documents/{doc_id}")
        assert detail.status_code == 200
        assert "Python and React" in detail.json()["content"]

        updated = client.put(
            f"/api/documents/{doc_id}",
            json={"content": "Guidely uses FastAPI, FAISS, and React Vite for internal tools.", "category": "Guide"},
        )
        assert updated.status_code == 200
        assert updated.json()["skipped"] is False

        removed = client.delete(f"/api/documents/{doc_id}")
        assert removed.status_code == 200
        assert removed.json()["deleted"] is True


def test_embeddings_persist_and_search():
    with TestClient(app) as client:
        client.post("/api/documents/reindex")
        persisted = client.post("/api/embeddings/persist", json={})
        assert persisted.status_code == 200
        assert persisted.json()["persisted_vectors"] >= 6

        listed = client.get("/api/embeddings?limit=10")
        assert listed.status_code == 200
        assert listed.json()["total_vectors"] >= 6

        found = client.post("/api/embeddings/search", json={"query": "How many PTO days do employees get?", "top_k": 3})
        assert found.status_code == 200
        filenames = [item["filename"] for item in found.json()["results"]]
        assert "policy.txt" in filenames


def test_ask_and_cache_hits():
    with TestClient(app) as client:
        client.post("/api/documents/reindex")
        queries = [
            "How many days of PTO do full-time employees get?",
            "What is the home office stipend amount?",
            "How do customers rotate their API keys?",
            "What are the Enterprise SEV-1 SLA response times?",
            "What is the annual learning and development budget?",
        ]
        for q in queries:
            first = client.post("/api/search/ask", json={"question": q, "top_k": 3})
            assert first.status_code == 200
            body = first.json()
            assert body["answer"]
            assert len(body["sources"]) >= 1

        before_new = metrics_service.embedding_new_generated
        for q in queries:
            second = client.post("/api/search/ask", json={"question": q, "top_k": 3})
            assert second.status_code == 200
            assert second.json()["cache_hit"] is True

        assert metrics_service.embedding_new_generated == before_new


def test_failure_handling_cases(monkeypatch):
    with TestClient(app) as client:
        client.post("/api/documents/reindex")

        empty_resp = client.post("/api/search/ask", json={"question": "   "})
        assert empty_resp.status_code == 400
        assert "question" in empty_resp.json()["detail"].lower()

        corrupted = client.post(
            "/api/documents/upload",
            files={"file": ("broken.txt", b"\x00\xff\xfe\xfdcorrupted", "text/plain")},
        )
        assert corrupted.status_code == 400
        assert "corrupted" in corrupted.json()["detail"].lower()

        no_results = client.post(
            "/api/search/ask",
            json={"question": "zxqjv purple elephant moonbeam spaceship"},
        )
        assert no_results.status_code == 404
        assert "no relevant" in no_results.json()["detail"].lower()

        monkeypatch.setenv("AI_PROVIDER", "openai")
        monkeypatch.setenv("OPENAI_API_KEY", "")
        missing_key = client.post(
            "/api/search/ask",
            json={"question": "What is the remote work policy?"},
        )
        assert missing_key.status_code == 503
        assert "OPENAI_API_KEY" in missing_key.json()["detail"]


def test_auth_roles_and_csv_export():
    with TestClient(app) as client:
        reader_block = client.post(
            "/api/documents/reindex",
            headers={"X-User-Role": "reader"},
        )
        assert reader_block.status_code == 403

        bad_login = client.post(
            "/api/auth/login",
            json={"role": "admin", "password": "wrong-password"},
        )
        assert bad_login.status_code == 401

        good_login = client.post(
            "/api/auth/login",
            json={"role": "admin", "password": "admin123"},
        )
        assert good_login.status_code == 200
        token = good_login.json()["token"]

        admin_ok = client.post(
            "/api/documents/reindex",
            headers={"X-User-Role": "admin", "X-Admin-Token": token},
        )
        assert admin_ok.status_code == 200

        csv_resp = client.get("/api/logs/export")
        assert csv_resp.status_code == 200
        assert "timestamp,question,latency_ms" in csv_resp.text
