from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.deps import get_current_user
from app.services.rag.chunking import chunk_document
from app.services.rag.generation import GroundedAnswer, answer_question
from app.services.rag.ingestion import (
    SourceType,
    get_saved_document,
    read_job_description,
    read_resume_file,
)
from app.services.rag.skill_gap import (
    DEFAULT_MAX_REQUIREMENTS,
    SkillGapReport,
    analyze_skill_gap,
)
from app.services.rag.vector_store import (
    delete_document,
    get_document,
    list_documents,
    save_document,
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # Align with app/routers/resume.py if it defines a limit

router = APIRouter(prefix="/api/rag", tags=["RAG"])


class IndexResponse(BaseModel):
    status: Literal["indexed", "reindexed", "unchanged"]
    document: dict[str, Any]
    chunk_count: int


class IndexSavedResumeRequest(BaseModel):
    source_id: str = Field(..., min_length=1)
    force_reindex: bool = False


class IndexJDRequest(BaseModel):
    text: str | None = None
    title: str | None = None
    source_id: str | None = None
    force_reindex: bool = False


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[UUID] | None = None
    source_type: SourceType | None = None
    top_k: int | None = Field(default=None, ge=1, le=50)
    min_similarity: float | None = Field(default=None, ge=0.0, le=1.0)


class SkillGapRequest(BaseModel):
    jd_document_id: UUID
    resume_document_id: UUID
    top_k: int | None = Field(default=None, ge=1, le=50)
    min_similarity: float | None = Field(default=None, ge=0.0, le=1.0)
    max_requirements: int = Field(default=DEFAULT_MAX_REQUIREMENTS, ge=1, le=50)


def _index_resume_bytes(
    user_id: str,
    filename: str,
    file_data: bytes,
    title: str | None,
    source_id: str | None,
    force_reindex: bool,
) -> dict[str, Any]:
    doc = read_resume_file(
        user_id=user_id,
        filename=filename,
        file_data=file_data,
        source_id=source_id,
        title=title,
    )
    chunks = chunk_document(doc)
    return save_document(doc, chunks, force_reindex=force_reindex)


def _raise_http_error(exc: Exception) -> None:
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, RuntimeError):
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    raise exc


@router.post("/index/resume", response_model=IndexResponse)
async def index_resume_upload(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    source_id: str | None = Form(default=None),
    force_reindex: bool = Form(default=False),
    user=Depends(get_current_user),
):
    """Upload a PDF/DOCX resume, chunk it, embed it, and store it in pgvector."""
    file_data = await file.read()
    if not file_data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds the 10 MB limit.")

    try:
        return await run_in_threadpool(
            _index_resume_bytes,
            str(user.id),
            file.filename or "resume",
            file_data,
            title.strip() if title else None,
            source_id.strip() if source_id else None,
            force_reindex,
        )
    except (ValueError, LookupError, RuntimeError) as exc:
        _raise_http_error(exc)


@router.post("/index/resume/saved", response_model=IndexResponse)
def index_saved_resume(
    body: IndexSavedResumeRequest,
    user=Depends(get_current_user),
):
    """Index an already-saved resume row from Supabase belonging to this user."""
    try:
        doc = get_saved_document(str(user.id), "resume", body.source_id.strip())
        chunks = chunk_document(doc)
        return save_document(doc, chunks, force_reindex=body.force_reindex)
    except (ValueError, LookupError, RuntimeError) as exc:
        _raise_http_error(exc)


@router.post("/index/jd", response_model=IndexResponse)
def index_job_description(
    body: IndexJDRequest,
    user=Depends(get_current_user),
):
    """Index either pasted JD text or an already-saved JD row (via source_id)."""
    has_text = bool((body.text or "").strip())
    source_id = (body.source_id or "").strip() or None

    if not has_text and not source_id:
        raise HTTPException(
            status_code=400,
            detail="Provide either pasted 'text' or a saved 'source_id'.",
        )

    try:
        if has_text:
            doc = read_job_description(
                user_id=str(user.id),
                text=body.text or "",
                title=body.title,
                source_id=source_id,
            )
        else:
            doc = get_saved_document(str(user.id), "jd", source_id or "")
        chunks = chunk_document(doc)
        return save_document(doc, chunks, force_reindex=body.force_reindex)
    except (ValueError, LookupError, RuntimeError) as exc:
        _raise_http_error(exc)


@router.get("/documents")
def list_rag_documents(
    source_type: SourceType | None = Query(default=None),
    user=Depends(get_current_user),
):
    """List indexed RAG documents belonging to the signed-in user."""
    try:
        return {"documents": list_documents(str(user.id), source_type=source_type)}
    except ValueError as exc:
        _raise_http_error(exc)


@router.get("/documents/{document_id}")
def get_rag_document(
    document_id: UUID,
    user=Depends(get_current_user),
):
    """Fetch metadata for one indexed document belonging to the signed-in user."""
    doc = get_document(str(user.id), str(document_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return doc


@router.delete("/documents/{document_id}")
def delete_rag_document(
    document_id: UUID,
    user=Depends(get_current_user),
):
    """Delete an indexed document and cascade-delete all of its chunks."""
    deleted = delete_document(str(user.id), str(document_id))
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True, "document_id": str(document_id)}


@router.post("/ask", response_model=GroundedAnswer)
def ask_rag(
    body: AskRequest,
    user=Depends(get_current_user),
):
    """Answer a question strictly from this user's indexed chunks with verified quotes."""
    doc_ids = (
        [str(doc_id) for doc_id in body.document_ids]
        if body.document_ids is not None
        else None
    )
    try:
        return answer_question(
            user_id=str(user.id),
            question=body.question,
            top_k=body.top_k,
            document_ids=doc_ids,
            source_type=body.source_type,
            min_similarity=body.min_similarity,
        )
    except (ValueError, LookupError, RuntimeError) as exc:
        _raise_http_error(exc)


@router.post("/skill-gap", response_model=SkillGapReport)
def analyze_rag_skill_gap(
    body: SkillGapRequest,
    user=Depends(get_current_user),
):
    """Compare an indexed JD against an indexed resume with evidence-backed statuses."""
    try:
        return analyze_skill_gap(
            user_id=str(user.id),
            jd_document_id=str(body.jd_document_id),
            resume_document_id=str(body.resume_document_id),
            top_k=body.top_k,
            min_similarity=body.min_similarity,
            max_requirements=body.max_requirements,
        )
    except (ValueError, LookupError, RuntimeError) as exc:
        _raise_http_error(exc)
