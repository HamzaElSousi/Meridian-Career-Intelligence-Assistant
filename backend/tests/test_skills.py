from __future__ import annotations

from app.analysis.skills import find_skills


def names(text: str) -> set[str]:
    return {skill.name for skill in find_skills(text)}


def test_javascript_does_not_count_as_java() -> None:
    found = names("JavaScript services and a Java worker")
    assert "JavaScript" in found
    assert "Java" in found


def test_reactive_and_rest_of_sentence_are_not_skills() -> None:
    found = names("We will handle the rest of the onboarding for a reactive UI.")
    assert "React" not in found
    assert "REST" not in found


def test_smart_on_fhir_does_not_double_count_when_it_is_the_only_mention() -> None:
    found = names("The integration team uses SMART on FHIR.")
    assert "SMART on FHIR" in found
    assert "FHIR" not in found


def test_separate_fhir_mention_still_counts() -> None:
    found = names("SMART on FHIR is in use. The partner also sends FHIR messages.")
    assert "SMART on FHIR" in found
    assert "FHIR" in found
