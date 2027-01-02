"""Application settings loaded from environment variables and `.env`."""

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings for Azure Storage, Azure AI Search, and embeddings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    azure_storage_account_url: AnyHttpUrl
    azure_storage_container_name: str = Field(default="raw-policies", min_length=1)
    azure_search_endpoint: AnyHttpUrl
    azure_search_index_name: str = Field(default="policies-index", min_length=1)
    embedding_model_name: str = Field(
        default="BAAI/bge-small-en-v1.5",
        min_length=1,
    )
    embedding_dimensions: int = Field(default=384, gt=0)

    reranker_model_name: str = Field(
        default="BAAI/bge-reranker-base",
        min_length=1,
    )
    retrieval_top_k: int = Field(default=15, gt=0)
    rerank_top_n: int = Field(default=5, gt=0)
    min_rerank_score: float = Field(default=0.35, ge=0.0, le=1.0)
    context_min_rerank_score: float = Field(default=0.15, ge=0.0, le=1.0)
    max_context_chunks: int = Field(default=3, gt=0)

    ollama_base_url: str = Field(
        default="http://localhost:11434",
        min_length=1,
    )
    ollama_model_name: str = Field(default="qwen2.5:7b", min_length=1)
    ollama_timeout_seconds: float = Field(default=180.0, gt=0)

    applicationinsights_connection_string: str | None = None
    otel_service_name: str = Field(
        default="policy-compliance-rag",
        min_length=1,
    )
