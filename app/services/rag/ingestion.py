import hashlib
import re
from typing import Literal

from langchain_core.documents import Document

from app.services.resume import extract_text

SourceType = Literal["resume", "jd"]
MIN_TEXT_LENGTH = 50  # Same minimum length used by existing resume and JD routes


def clean_text(raw: str) -> str:
    """Normalize line endings, whitespace, and control characters."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()

def get_text_hash(text: str) -> str:
    """Create a unique fingerprint for the text so we can spot duplicates or edits."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_text_length(raw: str, label: str) -> str:
    """Clean the text and stop early if it is empty or too short."""
    cleaned = clean_text(raw)
    if len(cleaned) < MIN_TEXT_LENGTH:
        raise ValueError(
            f"{label} text is empty or too short (need at least {MIN_TEXT_LENGTH} characters)."
        )
    return cleaned


def make_document(
    *,
    text: str,
    user_id: str,
    source_type: SourceType,
    title: str,
    source_id: str | None = None,
    filename: str | None = None,
) -> Document:
    """Wrap cleaned text and its details into a built-in LangChain Document."""
    return Document(
        page_content=text,
        metadata={
            "user_id": user_id,
            "source_type": source_type,
            "source_id": source_id,
            "title": title,
            "filename": filename,
            "char_count": len(text),
            "content_hash": get_text_hash(text),
        },
    )


def read_resume_file(
    user_id: str,
    filename: str,
    file_data: bytes,
    source_id: str | None = None,
    title: str | None = None,
) -> Document:
    """Read text from an uploaded PDF or DOCX resume and return a Document."""
    raw_text = extract_text(filename or "", file_data)
    cleaned = check_text_length(raw_text, "Resume")
    return make_document(
        text=cleaned,
        user_id=user_id,
        source_type="resume",
        title=(title or filename or "Resume").strip(),
        source_id=source_id,
        filename=filename or None,
    )


def read_job_description(
    user_id: str,
    text: str,
    title: str | None = None,
    source_id: str | None = None,
) -> Document:
    """Clean pasted job description text and return a Document."""
    cleaned = check_text_length(text, "Job description")
    return make_document(
        text=cleaned,
        user_id=user_id,
        source_type="jd",
        title=(title or "Job Description").strip(),
        source_id=source_id,
    )


def get_saved_document(
    user_id: str,
    source_type: SourceType,
    source_id: str,
) -> Document:
    """Fetch a saved resume or job description belonging to this user from Supabase."""
    if source_type not in ("resume", "jd"):
        raise ValueError("source_type must be 'resume' or 'jd'")

    from app.db import supabase

    table = "resumes" if source_type == "resume" else "job_descriptions"
    columns = "id,filename,text_content" if source_type == "resume" else "id,title,text_content"
    label = "Resume" if source_type == "resume" else "Job description"

    rows = (
        supabase.table(table)
        .select(columns)
        .eq("id", source_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
        .data
    )
    if not rows:
        raise LookupError(f"{label} not found")

    row = rows[0]
    cleaned = check_text_length(row.get("text_content") or "", label)
    filename = row.get("filename") if source_type == "resume" else None
    title = (filename or "Resume") if source_type == "resume" else (row.get("title") or "Job Description")

    return make_document(
        text=cleaned,
        user_id=user_id,
        source_type=source_type,
        title=title,
        source_id=str(row["id"]),
        filename=filename,
    )
