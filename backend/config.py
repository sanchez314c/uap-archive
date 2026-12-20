"""Application configuration via environment variables with sane defaults."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://postgres@localhost:5432/uap_archive"
    # Least-privilege role for the LLM SQL tool. Empty => analytical agent
    # disabled, falls back to RAG. See migration 004_agent_views.sql.
    database_ro_url: str = ""
    backend_port: int = 47143
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    asset_root: str = "/home/user/RAID/Personal-Files/UAP-Files"
    ai_api_key: str = ""
    ai_base_url: str = "https://api.z.ai/api/coding/paas/v4"
    ai_model: str = "glm-5.1"
    nara_cache_dir: str = "/tmp/uap-nara-cache"
    nara_cache_ttl_hours: int = 24
    default_page_size: int = 50
    max_page_size: int = 200


settings = Settings()
