from datetime import datetime, timezone
from typing import Any

from langchain_core.documents import Document

from app.config import settings
from app.db import supabase
from app.services.rag.embeddings import embed_query, embed_texts
from app.services.rag.ingestion import SourceType, get_text_hash

INSERT_BATCH_SIZE = 50  # Keeps each Supabase request small and fast


def _insert_chunks_in_batches(
    document_id: str,
    user_id: str,
    source_type: SourceType,
    chunks: list[Document],
    vectors: list[list[float]],
) -> None:
    """Save chunk text, metadata, and vectors to rag_chunks in small batches."""
    rows = [
        {
            "document_id": document_id,
            "user_id": user_id,
            "source_type": source_type,
            "chunk_index": chunk.metadata.get("chunk_index", index),
            "section": chunk.metadata.get("section", "general"),
            "content": chunk.page_content,
            "metadata": {
                key: value
                for key, value in chunk.metadata.items()
                if key != "user_id"
            },
            "embedding": vector,
        }
        for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
    ]

    for start in range(0, len(rows), INSERT_BATCH_SIZE):
        supabase.table("rag_chunks").insert(rows[start : start + INSERT_BATCH_SIZE]).execute()


def _find_existing_document(
    user_id: str,
    source_type: SourceType,
    source_id: str,
) -> dict[str, Any] | None:
    """Look up an already-indexed document matching this user and source row."""
    rows = (
        supabase.table("rag_documents")
        .select("*")
        .eq("user_id", user_id)
        .eq("source_type", source_type)
        .eq("source_id", source_id)
        .limit(1)
        .execute()
        .data
    )
    return rows[0] if rows else None


def save_document(
    doc: Document,
    chunks: list[Document],
    *,
    force_reindex: bool = False,
) -> dict[str, Any]:
    """Embed chunks and save (or update) a document in Supabase pgvector."""
    user_id = doc.metadata.get("user_id")
    source_type = doc.metadata.get("source_type")
    source_id = doc.metadata.get("source_id")
    title = doc.metadata.get("title") or ("Resume" if source_type == "resume" else "Job Description")
    filename = doc.metadata.get("filename")
    content_hash = doc.metadata.get("content_hash") or get_text_hash(doc.page_content)

    if not user_id:
        raise ValueError("Document metadata must include user_id.")
    if source_type not in ("resume", "jd"):
        raise ValueError("source_type must be 'resume' or 'jd'.")
    if not chunks:
        raise ValueError("At least one chunk is required before saving.")

    existing = _find_existing_document(user_id, source_type, source_id) if source_id else None

    # Skip re-embedding if this exact version is already indexed with the same model and size
    if (
        existing
        and not force_reindex
        and existing["content_hash"] == content_hash
        and existing["embedding_model"] == settings.rag_embedding_model
        and existing["embedding_dim"] == settings.rag_embedding_dim
    ):
        return {
            "status": "unchanged",
            "document": existing,
            "chunk_count": existing["chunk_count"],
        }

    # Create embeddings first so an API error never wipes out previously saved chunks
    vectors = embed_texts([chunk.page_content for chunk in chunks])
    now_iso = datetime.now(timezone.utc).isoformat()
    doc_payload = {
        "title": title,
        "filename": filename,
        "content_hash": content_hash,
        "embedding_model": settings.rag_embedding_model,
        "embedding_dim": settings.rag_embedding_dim,
        "chunk_count": len(chunks),
        "metadata": {"char_count": doc.metadata.get("char_count", len(doc.page_content))},
        "updated_at": now_iso,
    }

    if existing:
        document_id = existing["id"]
        supabase.table("rag_chunks").delete().eq("document_id", document_id).eq("user_id", user_id).execute()
        _insert_chunks_in_batches(document_id, user_id, source_type, chunks, vectors)
        updated = (
            supabase.table("rag_documents")
            .update(doc_payload)
            .eq("id", document_id)
            .eq("user_id", user_id)
            .execute()
            .data[0]
        )
        return {
            "status": "reindexed",
            "document": updated,
            "chunk_count": len(chunks),
        }

    created = (
        supabase.table("rag_documents")
        .insert(
            {
                "user_id": user_id,
                "source_type": source_type,
                "source_id": source_id,
                **doc_payload,
            }
        )
        .execute()
        .data[0]
    )
    document_id = created["id"]

    try:
        _insert_chunks_in_batches(document_id, user_id, source_type, chunks, vectors)
    except Exception:
        # Remove the empty parent row if saving chunks fails
        supabase.table("rag_documents").delete().eq("id", document_id).eq("user_id", user_id).execute()
        raise

    return {
        "status": "indexed",
        "document": created,
        "chunk_count": len(chunks),
    }


def search_chunks(
    user_id: str,
    query: str,
    *,
    match_count: int | None = None,
    document_ids: list[str] | None = None,
    source_type: SourceType | None = None,
    min_similarity: float | None = None,
) -> list[dict[str, Any]]:
    """Find the closest matching chunks for this user using match_rag_chunks RPC."""
    if not user_id:
        raise ValueError("user_id is required.")
    if source_type is not None and source_type not in ("resume", "jd"):
        raise ValueError("source_type must be 'resume', 'jd', or None.")
    if document_ids is not None and len(document_ids) == 0:
        return []

    raw_count = settings.rag_top_k if match_count is None else match_count
    safe_count = max(1, min(raw_count, 50))
    threshold = settings.rag_min_similarity if min_similarity is None else min_similarity

    query_vector = embed_query(query)
    result = supabase.rpc(
        "match_rag_chunks",
        {
            "p_user_id": user_id,
            "p_query_embedding": query_vector,
            "p_match_count": safe_count,
            "p_document_ids": document_ids,
            "p_source_type": source_type,
            "p_min_similarity": threshold,
        },
    ).execute()
    return result.data or []


def list_documents(
    user_id: str,
    source_type: SourceType | None = None,
) -> list[dict[str, Any]]:
    """List indexed RAG documents belonging to this user (newest first)."""
    if source_type is not None and source_type not in ("resume", "jd"):
        raise ValueError("source_type must be 'resume', 'jd', or None.")

    query = (
        supabase.table("rag_documents")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
    )
    if source_type is not None:
        query = query.eq("source_type", source_type)
    return query.execute().data or []


def get_document(user_id: str, document_id: str) -> dict[str, Any] | None:
    """Fetch one indexed document belonging to this user, or None if not found."""
    rows = (
        supabase.table("rag_documents")
        .select("*")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
        .data
    )
    return rows[0] if rows else None


def get_document_chunks(user_id: str, document_id: str) -> list[dict[str, Any]]:
    """Fetch saved chunks for one document (without sending heavy embedding vectors)."""
    rows = (
        supabase.table("rag_chunks")
        .select("id,document_id,source_type,chunk_index,section,content,metadata,created_at")
        .eq("document_id", document_id)
        .eq("user_id", user_id)
        .order("chunk_index")
        .execute()
        .data
    )
    return rows or []


def delete_document(user_id: str, document_id: str) -> bool:
    """Delete an indexed document and its chunks (cascaded by Postgres). Returns True if deleted."""
    res = (
        supabase.table("rag_documents")
        .delete()
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    return bool(res.data)
