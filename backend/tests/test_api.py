from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path) -> TestClient:
    settings = Settings(
        data_dir=str(tmp_path),
        llm_provider="local",
        static_dir="",
        openai_api_key="",
        anthropic_api_key="",
        openrouter_api_key="",
        log_level="WARNING",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_request_id(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["provider"] == "local"
    assert body["documents"] == 4
    assert response.headers["x-request-id"]


def test_sample_matrix_gaps_are_real(client: TestClient) -> None:
    body = client.get("/api/workspace").json()
    assert body["provider"]["name"] == "local"
    resume = next(doc for doc in body["documents"] if doc["doc_type"] == "resume")
    assert "#" not in resume["preview"]
    assert "outpatient clinic" in resume["preview"]
    titles = [row["title"] for row in body["matrix"]]
    assert titles[0].startswith("Helios")
    assert titles[1].startswith("Northwind")
    assert titles[2].startswith("Lumen")
    by_title = {row["title"]: row for row in body["matrix"]}
    helios = next(row for title, row in by_title.items() if title.startswith("Helios"))
    northwind = next(row for title, row in by_title.items() if title.startswith("Northwind"))
    lumen = next(row for title, row in by_title.items() if title.startswith("Lumen"))
    helios_gaps = {item["name"] for item in helios["gaps"]}
    assert {"FHIR", "LangGraph", "Kubernetes"} <= helios_gaps
    assert "Python" not in helios_gaps
    assert "Kafka" in {item["name"] for item in northwind["gaps"]}
    assert "HIPAA" in {item["name"] for item in lumen["gaps"]}
    assert northwind["overall"] > lumen["overall"]
    for row in body["matrix"]:
        for match in row["matched"]:
            assert match["name"] in body["resume_skills"]
            assert match["resume_chunk_id"]
            assert match["job_chunk_id"]
            assert match["resume_excerpt"]
        for gap in row["gaps"]:
            assert gap["name"] not in body["resume_skills"]
            assert gap["job_excerpt"]
            assert gap["resume_excerpt"] is None


def test_chat_missing_skills_for_job_two_is_grounded(client: TestClient) -> None:
    response = client.post(
        "/api/chat",
        json={"question": "What skills am I missing for Job #2?", "job_id": None},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["grounding"]["passed"] is True
    assert body["provider"] == "local"
    assert "Kafka" in body["answer"]
    assert body["scope_job_id"] == "sample-job-northwind"
    assert body["citations"]
    assert any("Kafka" in citation["text"] or "Kafka" in citation["title"] for citation in body["citations"])
    assert "you have kafka" not in body["answer"].lower()
    assert body["timing"]["retrieval_ms"] >= 0
    metrics = client.get("/metrics").json()
    assert metrics["chat_requests"] >= 1
    assert metrics["last_grounding_passed"] is True
    assert metrics["last_retrieval"]


def test_hallucinated_claim_is_denied(client: TestClient) -> None:
    response = client.post("/api/chat", json={"question": "Do I have neurosurgery experience?"})
    body = response.json()
    assert body["grounding"]["passed"] is True
    lowered = body["answer"].lower()
    assert "not" in lowered
    assert "you have neurosurgery" not in lowered
    assert "years of neurosurgery" not in lowered


def test_paste_job_and_delete(client: TestClient) -> None:
    created = client.post(
        "/api/jobs/text",
        json={
            "title": "Batch Role",
            "text": "# Batch Role\n\n## Requirements\n\nKubernetes and Python in production.\n",
        },
    )
    assert created.status_code == 200
    document_id = created.json()["id"]
    workspace = client.get("/api/workspace").json()
    assert any(row["title"] == "Batch Role" for row in workspace["matrix"])
    deleted = client.delete(f"/api/documents/{document_id}")
    assert deleted.status_code == 200
    workspace = client.get("/api/workspace").json()
    assert all(row["job_id"] != document_id for row in workspace["matrix"])


def test_upload_markdown_resume_replaces_sample(client: TestClient) -> None:
    payload = (
        b"# Casey Quinn\n\n## Skills\n\nPython and COBOL-free FastAPI work.\n\n"
        b"## Experience\n\nBuilt internal Python tools.\n"
    )
    response = client.post(
        "/api/resume",
        files={"file": ("casey.md", payload, "text/markdown")},
    )
    assert response.status_code == 200
    workspace = client.get("/api/workspace").json()
    titles = [doc["title"] for doc in workspace["documents"] if doc["doc_type"] == "resume"]
    assert titles == ["Casey Quinn"]
    assert "FastAPI" in workspace["resume_skills"]


def test_bad_question_is_rejected(client: TestClient) -> None:
    response = client.post("/api/chat", json={"question": "?"})
    assert response.status_code == 422
