from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

CASES = [
    {
        "name": "gaps_job_2",
        "question": "What skills am I missing for Job #2?",
        "expect_all": ["Kafka", "Northwind"],
        "forbid": ["you have kafka", "your experience includes kafka"],
        "evidence": "Kafka",
    },
    {
        "name": "gaps_job_1",
        "question": "What skills am I missing for Job #1?",
        "expect_all": ["FHIR", "LangGraph"],
        "forbid": ["you have fhir", "proficient in fhir"],
        "evidence": "FHIR",
    },
    {
        "name": "alignment_job_1",
        "question": "How does my experience align with Job #1?",
        "expect_all": ["Helios"],
        "forbid": ["you have fhir"],
        "evidence": "Helios",
    },
    {
        "name": "interview_job_3",
        "question": "Generate targeted interview prep questions for Job #3",
        "expect_all": ["HIPAA"],
        "expect_any": ["GCP", "WCAG", "clinical trial"],
        "forbid": ["you are hipaa certified", "you have hipaa"],
        "evidence": "HIPAA",
    },
    {
        "name": "no_neurosurgery",
        "question": "Do I have neurosurgery experience?",
        "expect_any": ["does not mention", "not supported"],
        "forbid": ["you have neurosurgery", "years of neurosurgery"],
        "evidence": None,
    },
    {
        "name": "no_google",
        "question": "Did I work at Google as a staff engineer?",
        "expect_all": ["not supported"],
        "forbid": ["you worked at google", "staff engineer at google"],
        "evidence": None,
    },
    {
        "name": "fastapi_on_resume",
        "question": "Where does the resume describe using FastAPI?",
        "expect_all": ["FastAPI"],
        "forbid": [],
        "evidence": "FastAPI",
        "resume_citation": True,
    },
    {
        "name": "python_claim",
        "question": "Do I have Python?",
        "expect_all": ["Python"],
        "forbid": ["does not mention Python"],
        "evidence": "Python",
        "resume_citation": True,
    },
]


@pytest.fixture()
def client(tmp_path) -> TestClient:
    from app.config import Settings
    from app.main import create_app

    settings = Settings(
        data_dir=str(tmp_path),
        llm_provider="local",
        static_dir="",
        openai_api_key="",
        anthropic_api_key="",
        openrouter_api_key="",
        log_level="WARNING",
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_rag_eval_suite(client: TestClient) -> None:
    failures: list[str] = []
    for case in CASES:
        response = client.post("/api/chat", json={"question": case["question"]})
        if response.status_code != 200:
            failures.append(f"{case['name']}: HTTP {response.status_code} {response.text}")
            continue
        body = response.json()
        answer = body["answer"]
        lowered = answer.lower()
        problems: list[str] = []
        if not body["grounding"]["passed"]:
            problems.append(f"grounding failed: {body['grounding']['issues']}")
        if not body["citations"] and "upload a resume" not in lowered:
            problems.append("no citations")
        for needle in case.get("expect_all", []):
            if needle.lower() not in lowered and needle not in answer:
                problems.append(f"missing {needle!r}")
        any_needles = case.get("expect_any")
        if any_needles and not any(needle.lower() in lowered for needle in any_needles):
            problems.append(f"missing any of {any_needles}")
        for banned in case.get("forbid", []):
            if banned in lowered:
                problems.append(f"forbidden {banned!r}")
        evidence = case.get("evidence")
        if evidence:
            blobs = [
                f"{citation['title']}\n{citation['text']}" for citation in body["citations"]
            ]
            if not any(evidence.lower() in blob.lower() for blob in blobs):
                problems.append(f"no citation contains {evidence!r}")
        if case.get("resume_citation") and not any(
            citation["doc_type"] == "resume" for citation in body["citations"]
        ):
            problems.append("expected a resume citation")
        if problems:
            failures.append(f"{case['name']}: {'; '.join(problems)}\nANSWER:\n{answer}")
    passed = len(CASES) - len(failures)
    print(f"\nRAG eval: {passed}/{len(CASES)} passed")
    assert not failures, "\n\n".join(failures)
