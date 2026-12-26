import re

from langchain_core.documents import Document
from pydantic import BaseModel, Field

from app.services.rag.generation import (
    GroundedAnswer,
    VerifiedCitation,
    _normalize_for_match,
)
from app.services.rag.skill_gap import SkillGapReport, _UNSAFE_PHRASES

# Ignore neutral disclaimers like "does not mean the candidate lacks this skill"
# before checking for unfair claims about what the candidate knows.
_NEGATED_DISCLAIMER = re.compile(
    r"does\s+not\s+mean\s+(?:the\s+candidate|they)\s+"
    r"(?:lacks?|does\s+not\s+know|doesn'?t\s+know|do\s+not\s+know|don'?t\s+know)\b[^.]*\.?",
    re.IGNORECASE,
)


class RetrievalCheckResult(BaseModel):
    passed: bool
    chunk_count: int
    unique_chunk_count: int
    duplicate_count: int
    empty_count: int
    sections_covered: list[str] = Field(default_factory=list)
    avg_similarity: float | None = None
    min_similarity: float | None = None
    max_similarity: float | None = None
    issues: list[str] = Field(default_factory=list)


class QACheckResult(BaseModel):
    passed: bool
    sufficient_evidence: bool
    citation_count: int
    verified_citation_count: int
    invalid_citation_count: int
    citation_match_rate: float
    unsafe_phrase_found: str | None = None
    issues: list[str] = Field(default_factory=list)


class SkillGapCheckResult(BaseModel):
    passed: bool
    total_requirements: int
    jd_citation_match_rate: float
    resume_citation_match_rate: float
    invalid_jd_citation_count: int
    invalid_resume_citation_count: int
    unsafe_wording_count: int
    summary_matches_items: bool
    issues: list[str] = Field(default_factory=list)


def find_unsafe_wording(text: str) -> str | None:
    """Return the first unfair phrase found (ignoring neutral disclaimers), or None."""
    without_disclaimer = _NEGATED_DISCLAIMER.sub("", text or "")
    match = _UNSAFE_PHRASES.search(without_disclaimer)
    return match.group(0) if match else None


def _quote_exists_in_docs(citation: VerifiedCitation, docs: list[Document]) -> bool:
    """Check whether a cited quote appears word-for-word in its source chunk."""
    norm_quote = _normalize_for_match(citation.quote)
    if len(norm_quote) < 2:
        return False

    # If chunks carry real chunk_ids, require the quote to match that exact chunk.
    by_chunk_id = {
        str(doc.metadata["chunk_id"]): doc
        for doc in docs
        if doc.metadata.get("chunk_id") is not None
    }
    if citation.chunk_id in by_chunk_id:
        return norm_quote in _normalize_for_match(by_chunk_id[citation.chunk_id].page_content)

    # Fallback for raw in-memory chunks that do not have chunk_id assigned yet.
    return any(norm_quote in _normalize_for_match(doc.page_content) for doc in docs)


def check_retrieval(
    docs: list[Document],
    *,
    min_expected_chunks: int = 1,
) -> RetrievalCheckResult:
    """Check retrieved chunks for duplicates, empty text, section spread, and similarity."""
    issues: list[str] = []
    seen_keys: set[str] = set()
    duplicate_count = 0
    empty_count = 0
    sections: list[str] = []
    similarities: list[float] = []

    for doc in docs:
        content = (doc.page_content or "").strip()
        if not content:
            empty_count += 1

        chunk_key = str(doc.metadata.get("chunk_id") or _normalize_for_match(content))
        if chunk_key in seen_keys:
            duplicate_count += 1
        else:
            seen_keys.add(chunk_key)

        section = str(doc.metadata.get("section") or "general")
        if section not in sections:
            sections.append(section)

        sim = doc.metadata.get("similarity")
        if isinstance(sim, (int, float)):
            similarities.append(float(sim))

    if len(docs) < min_expected_chunks:
        issues.append(
            f"Retrieved {len(docs)} chunk(s), fewer than expected minimum ({min_expected_chunks})."
        )
    if empty_count > 0:
        issues.append(f"Found {empty_count} empty chunk(s).")
    if duplicate_count > 0:
        issues.append(f"Found {duplicate_count} duplicate chunk(s).")

    return RetrievalCheckResult(
        passed=len(issues) == 0,
        chunk_count=len(docs),
        unique_chunk_count=len(seen_keys),
        duplicate_count=duplicate_count,
        empty_count=empty_count,
        sections_covered=sections,
        avg_similarity=round(sum(similarities) / len(similarities), 3) if similarities else None,
        min_similarity=round(min(similarities), 3) if similarities else None,
        max_similarity=round(max(similarities), 3) if similarities else None,
        issues=issues,
    )


def check_qa_answer(
    result: GroundedAnswer,
    source_docs: list[Document],
    *,
    expect_sufficient: bool | None = None,
) -> QACheckResult:
    """Verify citation accuracy, evidence flag consistency, and safe wording on a Q&A answer."""
    issues: list[str] = []

    if not (result.answer or "").strip():
        issues.append("Answer text is empty.")

    if expect_sufficient is not None and result.sufficient_evidence != expect_sufficient:
        issues.append(
            f"Expected sufficient_evidence={expect_sufficient}, got {result.sufficient_evidence}."
        )

    verified = 0
    invalid = 0
    for citation in result.citations:
        if _quote_exists_in_docs(citation, source_docs):
            verified += 1
        else:
            invalid += 1
            issues.append(f"Citation [{citation.label}] quote was not found in source chunks.")

    if result.sufficient_evidence and len(result.citations) == 0:
        issues.append("sufficient_evidence is True, but no citations were attached.")
    if not result.sufficient_evidence and len(result.citations) > 0:
        issues.append("sufficient_evidence is False, but citations were still attached.")

    unsafe_phrase = find_unsafe_wording(result.answer)
    if unsafe_phrase:
        issues.append(f"Answer used unfair wording: {unsafe_phrase!r}.")

    total_cits = len(result.citations)
    match_rate = round(verified / total_cits, 3) if total_cits > 0 else (1.0 if not result.sufficient_evidence else 0.0)

    return QACheckResult(
        passed=len(issues) == 0,
        sufficient_evidence=result.sufficient_evidence,
        citation_count=total_cits,
        verified_citation_count=verified,
        invalid_citation_count=invalid,
        citation_match_rate=match_rate,
        unsafe_phrase_found=unsafe_phrase,
        issues=issues,
    )


def check_skill_gap_report(
    report: SkillGapReport,
    jd_docs: list[Document],
    resume_docs: list[Document],
) -> SkillGapCheckResult:
    """Audit a SkillGapReport for quote accuracy, status rules, summary math, and safe wording."""
    issues: list[str] = []

    jd_total = 0
    jd_invalid = 0
    resume_total = 0
    resume_invalid = 0
    unsafe_count = 0

    counts = {
        "demonstrated": 0,
        "partially_demonstrated": 0,
        "not_found": 0,
        "not_assessable": 0,
    }

    if not (report.disclaimer or "").strip():
        issues.append("Report disclaimer is missing.")
    elif find_unsafe_wording(report.disclaimer):
        unsafe_count += 1
        issues.append("Report disclaimer contains unfair wording.")

    for item in report.requirements:
        counts[item.status] += 1

        if not item.jd_citations:
            issues.append(f"[{item.req_id}] {item.skill}: missing JD citation.")
        for cit in item.jd_citations:
            jd_total += 1
            if not _quote_exists_in_docs(cit, jd_docs):
                jd_invalid += 1
                issues.append(f"[{item.req_id}] JD citation [{cit.label}] not found in JD chunks.")

        if item.status in ("demonstrated", "partially_demonstrated"):
            if not item.evidence_citations:
                issues.append(
                    f"[{item.req_id}] {item.skill}: status={item.status} requires at least one resume quote."
                )
            for cit in item.evidence_citations:
                resume_total += 1
                if not _quote_exists_in_docs(cit, resume_docs):
                    resume_invalid += 1
                    issues.append(
                        f"[{item.req_id}] Resume citation [{cit.label}] not found in resume chunks."
                    )
        else:
            if item.evidence_citations:
                issues.append(
                    f"[{item.req_id}] {item.skill}: status={item.status} should have zero resume citations."
                )

        if item.status in ("not_found", "not_assessable", "partially_demonstrated"):
            bad = find_unsafe_wording(item.explanation)
            if bad:
                unsafe_count += 1
                issues.append(f"[{item.req_id}] {item.skill}: unfair wording {bad!r} in explanation.")

    summary_matches = (
        report.summary.total == len(report.requirements)
        and report.summary.demonstrated == counts["demonstrated"]
        and report.summary.partially_demonstrated == counts["partially_demonstrated"]
        and report.summary.not_found == counts["not_found"]
        and report.summary.not_assessable == counts["not_assessable"]
    )
    if not summary_matches:
        issues.append("Report summary counts do not match the requirement items.")

    jd_rate = round((jd_total - jd_invalid) / jd_total, 3) if jd_total > 0 else 1.0
    resume_rate = round((resume_total - resume_invalid) / resume_total, 3) if resume_total > 0 else 1.0

    return SkillGapCheckResult(
        passed=len(issues) == 0,
        total_requirements=len(report.requirements),
        jd_citation_match_rate=jd_rate,
        resume_citation_match_rate=resume_rate,
        invalid_jd_citation_count=jd_invalid,
        invalid_resume_citation_count=resume_invalid,
        unsafe_wording_count=unsafe_count,
        summary_matches_items=summary_matches,
        issues=issues,
    )
