from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Server
    host: str = "0.0.0.0"
    port: int = 8001
    log_level: str = "INFO"
    log_format: str = "json"

    # ChromaDB
    chroma_host: str = "chromadb"
    chroma_port: int = 8000
    chroma_collection_name: str = "synapse_knowledge_base"

    # External APIs
    news_api_key: str = ""

    # Embedding model (for knowledge base)
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    @property
    def chroma_url(self) -> str:
        return f"http://{self.chroma_host}:{self.chroma_port}"


settings = Settings()
