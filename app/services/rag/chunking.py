import re

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.services.rag.ingestion import SourceType

# LangChain does not include a built-in section detector for plain-text resumes/JDs,
# so we label sections here and let LangChain's splitter do the actual chunking.
RESUME_SECTIONS: dict[str, tuple[str, ...]] = {
    "summary": ("professional summary", "career objective", "summary", "objective", "profile", "about"),
    "skills": ("technical skills", "core competencies", "tech stack", "technologies", "skills", "tools"),
    "experience": ("professional experience", "work experience", "employment history", "experience", "employment", "internships", "internship"),
    "projects": ("academic projects", "personal projects", "key projects", "projects"),
    "education": ("academic background", "qualifications", "education", "academics"),
    "certifications": ("certifications", "certificates", "licenses", "courses"),
    "achievements": ("accomplishments", "extracurricular", "achievements", "awards", "honors"),
}

JD_SECTIONS: dict[str, tuple[str, ...]] = {
    "overview": ("about the role", "role summary", "job summary", "about us", "overview", "company"),
    "responsibilities": ("key responsibilities", "role and responsibilities", "what you will do", "what you'll do", "responsibilities", "duties"),
    "requirements": ("minimum qualifications", "required qualifications", "required skills", "what we are looking for", "what we're looking for", "requirements", "qualifications", "must have", "skills required"),
    "preferred": ("preferred qualifications", "nice to have", "good to have", "preferred", "bonus", "plus"),
    "compensation": ("what we offer", "compensation", "benefits", "perks", "salary"),
}


def _build_aliases(section_map: dict[str, tuple[str, ...]]) -> list[tuple[str, str]]:
    """Put longer heading names first so 'preferred qualifications' matches before 'qualifications'."""
    pairs = [(alias, section) for section, aliases in section_map.items() for alias in aliases]
    return sorted(pairs, key=lambda item: len(item[0]), reverse=True)


_RESUME_ALIASES = _build_aliases(RESUME_SECTIONS)
_JD_ALIASES = _build_aliases(JD_SECTIONS)


def _detect_section_heading(line: str, source_type: SourceType) -> str | None:
    """Return a section label if this line looks like a heading, otherwise None."""
    stripped = line.strip()
    if not stripped or len(stripped) > 60:
        return None

    ends_with_colon = stripped.endswith(":")
    # Remove leading bullets/symbols, trailing colons, and extra spaces, then lowercase
    normalized = re.sub(r"^[#*\-\u2022\s]+", "", stripped)
    normalized = re.sub(r"[:\s#*]+$", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).lower()
    if not normalized:
        return None

    aliases = _RESUME_ALIASES if source_type == "resume" else _JD_ALIASES
    for alias, section in aliases:
        # Exact heading match (e.g. "Skills", "Work Experience")
        if normalized == alias:
            return section
        # Heading ending with a colon (e.g. "Technical Skills Overview:")
        if ends_with_colon and normalized.startswith(alias + " "):
            return section
        # Short combined heading (e.g. "Technical Skills & Tools")
        if len(normalized.split()) <= 5 and re.match(
            rf"^{re.escape(alias)}\s*(&|and|/)\s+\w+", normalized
        ):
            return section
    return None


def split_into_sections(text: str, source_type: SourceType) -> list[tuple[str, str]]:
    """Group lines under each detected heading so chunks do not mix unrelated parts."""
    sections: list[tuple[str, str]] = []
    current_section = "general"
    pending_heading: str | None = None
    body_lines: list[str] = []

    # It combines the collected lines and saves them as a section.
    def flush() -> None:
        body = "\n".join(body_lines).strip()
        if not body:
            return
        block = f"{pending_heading}\n{body}" if pending_heading else body
        sections.append((current_section, block))

    for line in text.split("\n"):
        detected = _detect_section_heading(line, source_type)
        if detected is not None:
            flush()
            current_section = detected
            pending_heading = line.strip()
            body_lines = []
        else:
            body_lines.append(line)

    flush()
    return sections if sections else [("general", text)]


def chunk_document(
    doc: Document,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    max_chunks: int | None = None,
) -> list[Document]:
    """Label each section, then split it into overlapping chunks using LangChain."""
    if chunk_size is None or chunk_overlap is None or max_chunks is None:
        from app.config import settings

        chunk_size = settings.rag_chunk_size if chunk_size is None else chunk_size
        chunk_overlap = settings.rag_chunk_overlap if chunk_overlap is None else chunk_overlap
        max_chunks = settings.rag_max_chunks_per_doc if max_chunks is None else max_chunks

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be 0 or more and smaller than chunk_size")

    source_type = doc.metadata.get("source_type", "resume")
    if source_type not in ("resume", "jd"):
        raise ValueError("source_type must be 'resume' or 'jd'")

    # Wrap each section in a Document so LangChain copies all metadata automatically
    section_docs = [
        Document(
            page_content=section_text,
            metadata={**doc.metadata, "section": section_name},
        )
        for section_name, section_text in split_into_sections(doc.page_content, source_type)
    ]

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        add_start_index=True,  # Position inside that section block
    )
    chunks = splitter.split_documents(section_docs)

    if not chunks:
        raise ValueError("No usable text chunks were created from this document.")
    if len(chunks) > max_chunks:
        raise ValueError(
            f"This document created {len(chunks)} chunks, which is over the limit ({max_chunks})."
        )

    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = index
        chunk.metadata["char_count"] = len(chunk.page_content)

    return chunks
