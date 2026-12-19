from __future__ import annotations

from app.guardrails.grounding import verify
from app.textutil import split_sentences


class _Chunk:
    def __init__(self, text: str, title: str = "Alex Rivera") -> None:
        self.text = text
        self.title = title
        self.section = "experience"


def test_quotes_with_internal_periods_stay_intact() -> None:
    text = 'Closest resume passage: "Shipped the service in 2019. It used Python." [c:resume:0].'
    assert split_sentences(text) == [text]


def test_uncited_skill_fails() -> None:
    chunks = {"resume:0": _Chunk("Python and FastAPI.")}
    report = verify("The resume mentions Kubernetes.", chunks, "Python and FastAPI.")
    assert not report.passed
    assert any("citation" in issue.problem.lower() for issue in report.issues)


def test_invented_skill_fails_even_with_a_citation() -> None:
    chunks = {"resume:0": _Chunk("Python and FastAPI on AWS.")}
    report = verify(
        "The resume mentions Kubernetes [c:resume:0].",
        chunks,
        "Python and FastAPI on AWS.",
    )
    assert not report.passed
    assert any("Kubernetes" in issue.problem for issue in report.issues)


def test_absence_is_allowed_when_the_resume_really_lacks_the_skill() -> None:
    chunks = {
        "resume:0": _Chunk("Python and FastAPI.", title="Alex Rivera"),
        "job:0": _Chunk("Kubernetes for the shared cluster.", title="Helios"),
    }
    answer = (
        "Kubernetes is named in the posting [c:job:0] "
        "and the resume does not mention Kubernetes [c:resume:0]."
    )
    report = verify(answer, chunks, "Python and FastAPI.")
    assert report.passed, report.issues


def test_false_denial_of_a_real_skill_fails() -> None:
    chunks = {"resume:0": _Chunk("Python and FastAPI.")}
    report = verify(
        "The resume does not mention Python [c:resume:0].",
        chunks,
        "Python and FastAPI.",
    )
    assert not report.passed


def test_unknown_citation_fails() -> None:
    report = verify("The resume mentions Python [c:missing].", {}, "Python")
    assert not report.passed
