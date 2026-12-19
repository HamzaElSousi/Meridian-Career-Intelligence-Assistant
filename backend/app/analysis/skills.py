from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    patterns: tuple[str, ...]

    def compiled(self) -> list[re.Pattern[str]]:
        return [re.compile(pattern, re.IGNORECASE) for pattern in self.patterns]


# Longer phrases are listed first so span occupancy keeps "SMART on FHIR" from also
# counting as a bare FHIR hit on the same characters. Java stays behind JavaScript.
SKILLS: tuple[Skill, ...] = (
    Skill("SMART on FHIR", (r"smart on fhir",)),
    Skill("Clinical trials", (r"clinical trials?",)),
    Skill("GitHub Actions", (r"github actions",)),
    Skill("CI/CD", (r"ci/cd", r"continuous integration", r"continuous delivery")),
    Skill("OpenAI API", (r"openai",)),
    Skill("Vector search", (r"vector search", r"vector database", r"pgvector")),
    Skill("Next.js", (r"next\.?js",)),
    Skill("Node.js", (r"node\.?js", r"nodejs")),
    Skill("PostgreSQL", (r"postgres(?:ql)?",)),
    Skill("Elasticsearch", (r"elasticsearch", r"elastic search")),
    Skill("JavaScript", (r"javascript",)),
    Skill("TypeScript", (r"typescript",)),
    Skill("LangGraph", (r"langgraph",)),
    Skill("LangChain", (r"langchain",)),
    Skill("Kubernetes", (r"kubernetes", r"\bk8s\b")),
    Skill("Terraform", (r"terraform",)),
    Skill("scikit-learn", (r"scikit-learn", r"sklearn")),
    Skill("TensorFlow", (r"tensorflow",)),
    Skill("Microservices", (r"microservices",)),
    Skill("Embeddings", (r"embeddings?",)),
    Skill("Snowflake", (r"snowflake",)),
    Skill("MongoDB", (r"mongodb",)),
    Skill("GraphQL", (r"graphql",)),
    Skill("FastAPI", (r"fastapi",)),
    Skill("PyTorch", (r"pytorch",)),
    Skill("Airflow", (r"airflow",)),
    Skill("Django", (r"django",)),
    Skill("Docker", (r"docker",)),
    Skill("Python", (r"python",)),
    Skill("React", (r"\breact(?:\.js)?\b",)),
    Skill("pytest", (r"pytest",)),
    Skill("HIPAA", (r"hipaa",)),
    Skill("FHIR", (r"fhir",)),
    Skill("ICD-10", (r"icd-10", r"icd10")),
    Skill("Kafka", (r"kafka",)),
    Skill("Redis", (r"redis",)),
    Skill("Figma", (r"figma",)),
    Skill("Linux", (r"linux",)),
    Skill("Flask", (r"flask",)),
    Skill("MySQL", (r"mysql",)),
    Skill("Azure", (r"azure",)),
    Skill("WCAG", (r"wcag",)),
    Skill("HL7", (r"hl7",)),
    Skill("RAG", (r"\brag\b", r"retrieval-augmented", r"retrieval augmented")),
    Skill("AWS", (r"\baws\b", r"amazon web services")),
    Skill("GCP", (r"\bgcp\b", r"google cloud")),
    Skill("SQL", (r"\bsql\b",)),
    Skill("EHR", (r"\behr\b", r"electronic health record")),
    Skill("REST", (r"restful", r"rest api(?:s)?")),
    Skill("Java", (r"\bjava(?!script)\b",)),
    Skill("DICOM", (r"dicom",)),
    Skill("Spark", (r"apache spark", r"\bspark\b")),
    Skill("C#", (r"c#", r"csharp")),
    Skill("Ruby", (r"\bruby\b",)),
    Skill("Rust", (r"\brust\b",)),
    Skill("Vue", (r"\bvue(?:\.js)?\b",)),
    Skill("HTML", (r"\bhtml\b",)),
    Skill("CSS", (r"\bcss\b",)),
    Skill("dbt", (r"\bdbt\b",)),
)


def find_skills(text: str) -> list[Skill]:
    """Return skills in catalog order. Overlapping spans keep the longer phrase."""
    occupied: list[tuple[int, int]] = []
    found: list[Skill] = []
    ranked = sorted(SKILLS, key=lambda skill: max(len(item) for item in skill.patterns), reverse=True)
    for skill in ranked:
        matched = False
        for pattern in skill.compiled():
            for match in pattern.finditer(text):
                span = match.span()
                if _overlaps(span, occupied):
                    continue
                occupied.append(span)
                matched = True
        if matched:
            found.append(skill)
    order = {skill.name: index for index, skill in enumerate(SKILLS)}
    found.sort(key=lambda skill: order[skill.name])
    return found


def skill_in_text(skill: Skill, text: str) -> bool:
    return any(pattern.search(text) for pattern in skill.compiled())


def skill_by_name(name: str) -> Skill | None:
    for skill in SKILLS:
        if skill.name.lower() == name.lower():
            return skill
    return None


def first_match_span(skill: Skill, text: str) -> tuple[int, int] | None:
    for pattern in skill.compiled():
        match = pattern.search(text)
        if match and not _inside_longer_skill(skill, match.span(), text):
            return match.span()
    return None


def _inside_longer_skill(skill: Skill, span: tuple[int, int], text: str) -> bool:
    for other in SKILLS:
        if other.name == skill.name:
            continue
        if max(len(item) for item in other.patterns) <= max(len(item) for item in skill.patterns):
            continue
        for pattern in other.compiled():
            for match in pattern.finditer(text):
                if match.start() <= span[0] and match.end() >= span[1]:
                    return True
    return False


def _overlaps(span: tuple[int, int], occupied: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(start < other_end and end > other_start for other_start, other_end in occupied)
