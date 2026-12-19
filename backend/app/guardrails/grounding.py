from __future__ import annotations

import re
from dataclasses import dataclass

from app.analysis.skills import find_skills, skill_in_text
from app.textutil import iter_answer_sentences

_CITATION = re.compile(r"\[c:([^\]]+)\]")
_QUOTE = re.compile(r'"([^"]{12,})"')
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_NEGATION = re.compile(
    r"\b(not|no|missing|gap|gaps|absent|without|doesn't|does not|do not|didn't|did not|never)\b",
    re.IGNORECASE,
)


@dataclass
class GroundingIssue:
    sentence: str
    problem: str


@dataclass
class GroundingReport:
    passed: bool
    issues: list[GroundingIssue]


def verify(answer: str, chunks_by_id: dict[str, object], resume_text: str) -> GroundingReport:
    """Flag claims that are not tied to a real passage.

    A skill stated as present must occur in a cited passage. A skill the answer
    says the resume lacks is allowed only when the full resume also lacks it.
    """
    issues: list[GroundingIssue] = []
    if not answer.strip():
        return GroundingReport(False, [GroundingIssue("", "The answer was empty.")])

    for sentence in iter_answer_sentences(answer):
        citation_ids = _CITATION.findall(sentence)
        unknown = [cid for cid in citation_ids if cid not in chunks_by_id]
        if unknown:
            issues.append(GroundingIssue(sentence, f"Unknown citation: {', '.join(unknown)}."))
            continue
        if not citation_ids:
            if _needs_citation(sentence):
                issues.append(GroundingIssue(sentence, "Factual sentence has no citation."))
            continue
        blob = _blob(citation_ids, chunks_by_id)
        cited_text = _cited_text(citation_ids, chunks_by_id)
        for skill in find_skills(sentence):
            present = skill_in_text(skill, blob)
            on_resume = skill_in_text(skill, resume_text)
            negative = _NEGATION.search(sentence) is not None
            about_resume = "resume" in sentence.lower()
            if present:
                if negative and on_resume and about_resume:
                    issues.append(
                        GroundingIssue(
                            sentence,
                            f"The resume does mention {skill.name}, so this denial is unsupported.",
                        )
                    )
                continue
            if negative and about_resume and not on_resume:
                continue
            issues.append(GroundingIssue(sentence, f"{skill.name} is not in the cited passage."))
        cited_squashed = _squash(cited_text)
        for quote in _QUOTE.findall(sentence):
            if _squash(quote) not in cited_squashed:
                issues.append(GroundingIssue(sentence, "Quoted text is not an exact passage excerpt."))
        for year in _YEAR.findall(sentence):
            if year not in cited_text and year not in blob:
                issues.append(GroundingIssue(sentence, f"Year {year} is not in the cited passage."))
    return GroundingReport(passed=not issues, issues=issues)


def _needs_citation(sentence: str) -> bool:
    lowered = sentence.lower()
    if lowered.startswith("upload a resume"):
        return False
    if find_skills(sentence) or _QUOTE.search(sentence) or _YEAR.search(sentence):
        return True
    return len(sentence.split()) > 8


def _blob(citation_ids: list[str], chunks_by_id: dict[str, object]) -> str:
    parts: list[str] = []
    for cid in citation_ids:
        chunk = chunks_by_id[cid]
        parts.extend(
            [
                str(getattr(chunk, "title", "")),
                str(getattr(chunk, "section", "")),
                str(getattr(chunk, "text", "")),
            ]
        )
    return "\n".join(parts)


def _cited_text(citation_ids: list[str], chunks_by_id: dict[str, object]) -> str:
    return "\n".join(str(getattr(chunks_by_id[cid], "text", "")) for cid in citation_ids)


def _squash(text: str) -> str:
    return " ".join(text.replace('"', "").replace("'", "").split())
