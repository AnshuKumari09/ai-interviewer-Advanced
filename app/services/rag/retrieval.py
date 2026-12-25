from typing import Any

from langchain_core.documents import Document

from app.services.rag.ingestion import SourceType
from app.services.rag.vector_store import search_chunks


def _row_to_document(row: dict[str, Any]) -> Document:
    """Turn a match_rag_chunks row into a built-in LangChain Document."""
    stored_meta = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    return Document(
        page_content=row.get("content") or "",
        metadata={
            **stored_meta,
            "chunk_id": str(row["id"]),
            "document_id": str(row["document_id"]),
            "source_type": row["source_type"],
            "chunk_index": row["chunk_index"],
            "section": row.get("section") or "general",
            "similarity": float(row.get("similarity") or 0.0),
        },
    )


def retrieve_chunks(
    user_id: str,
    query: str,
    *,
    top_k: int | None = None,
    document_ids: list[str] | None = None,
    source_type: SourceType | None = None,
    min_similarity: float | None = None,
) -> list[Document]:
    """Find this user's best matching chunks and return them as LangChain Documents."""
    rows = search_chunks(
        user_id=user_id,
        query=query,
        match_count=top_k,
        document_ids=document_ids,
        source_type=source_type,
        min_similarity=min_similarity,
    )

    docs: list[Document] = []
    seen_ids: set[str] = set()
    for row in rows:
        chunk_id = str(row.get("id", ""))
        if not chunk_id or chunk_id in seen_ids:
            continue
        seen_ids.add(chunk_id)
        docs.append(_row_to_document(row))

    return docs


def format_chunks_for_prompt(docs: list[Document]) -> tuple[str, dict[str, Document]]:
    """Label each chunk (C1, C2, ...) and build the text block passed to Gemini."""
    blocks: list[str] = []
    chunk_map: dict[str, Document] = {}

    for number, doc in enumerate(docs, start=1):
        label = f"C{number}"
        chunk_map[label] = doc
        source_type = doc.metadata.get("source_type", "unknown")
        section = doc.metadata.get("section", "general")
        chunk_index = doc.metadata.get("chunk_index", 0)
        similarity = doc.metadata.get("similarity", 0.0)

        blocks.append(
            f"[{label}] type={source_type} | section={section} | "
            f"chunk={chunk_index} | similarity={similarity:.3f}\n"
            f"{doc.page_content}"
        )

    return "\n\n---\n\n".join(blocks), chunk_map
