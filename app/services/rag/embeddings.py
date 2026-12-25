from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import settings


def get_embeddings_client() -> GoogleGenerativeAIEmbeddings:
    """Create a LangChain Gemini embeddings client using GOOGLE_API_KEY from .env."""
    if not settings.google_api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is not set. Add it to your .env file before indexing or searching."
        )
    return GoogleGenerativeAIEmbeddings(
        model=settings.rag_embedding_model,
        google_api_key=settings.google_api_key,
    )


def _check_vector_size(vector: list[float], expected_dim: int) -> None:
    """Stop early if the model returns a vector size that does not match pgvector."""
    if len(vector) != expected_dim:
        raise ValueError(
            f"Expected {expected_dim}-dimension vector, got {len(vector)}. "
            "Check RAG_EMBEDDING_DIM and vector(...) in sql/rag_pgvector.sql."
        )


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn document chunks into vectors for saving in Supabase pgvector."""
    if not texts:
        return []

    client = get_embeddings_client()
    vectors = client.embed_documents(
        texts,
        task_type="RETRIEVAL_DOCUMENT",
        output_dimensionality=settings.rag_embedding_dim,
    )
    if len(vectors) != len(texts):
        raise RuntimeError(
            f"Expected {len(texts)} embeddings from Gemini, got {len(vectors)}."
        )
    for vector in vectors:
        _check_vector_size(vector, settings.rag_embedding_dim)
    return vectors


def embed_query(question: str) -> list[float]:
    """Turn a user's question or search text into a query vector."""
    cleaned = (question or "").strip()
    if not cleaned:
        raise ValueError("Search query cannot be empty.")

    client = get_embeddings_client()
    vector = client.embed_query(
        cleaned,
        task_type="RETRIEVAL_QUERY",
        output_dimensionality=settings.rag_embedding_dim,
    )
    _check_vector_size(vector, settings.rag_embedding_dim)
    return vector
