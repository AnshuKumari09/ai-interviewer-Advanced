from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AliasChoices, Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )
    supabase_url: str
    supabase_service_key: str
    supabase_anon_key: str
    groq_api_key: str
    sarvam_api_key: str
    groq_model: str = "openai/gpt-oss-120b"
    groq_fast_model: str = "openai/gpt-oss-20b"

    # Rag configuration settings
    google_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "GOOGLE_API_KEY",
            "google_api_key",
            "GEMINI_API_KEY",
            "gemini_api_key",
        ),
    )
    rag_embedding_model: str = "gemini-embedding-001"
    rag_generation_model: str = "gemini-3.5-flash-lite"
    rag_generation_temperature: float = 0.0
    rag_embedding_dim: int = 768  # Must match vector(<dim>) in sql/rag_pgvector.sql
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 120
    rag_top_k: int = 5
    rag_min_similarity: float = 0.25
    rag_max_chunks_per_doc: int = 200


settings = Settings()
