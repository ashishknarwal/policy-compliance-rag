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
