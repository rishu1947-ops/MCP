from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8002
    log_level: str = "INFO"
    log_format: str = "json"

    # LLM
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_model: str = "claude-sonnet-4-6"

    # MCP
    mcp_server_url: str = "http://mcp-server:8001/sse"

    # Redis
    redis_url: str = "redis://redis:6379/0"
    redis_cache_ttl_seconds: int = 3600
    semantic_cache_similarity_threshold: float = 0.92
    agent_memory_window: int = 20       # max messages kept per session
    agent_memory_ttl_seconds: int = 86400  # 24h

    # Agent behaviour
    agent_max_iterations: int = 15
    agent_timeout_seconds: int = 120

    # LangFuse
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Embeddings (for semantic cache)
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2"


settings = Settings()
