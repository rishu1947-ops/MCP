from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    log_format: str = "json"

    # Auth
    api_key: str = "synapse-dev-key-change-in-prod"

    # Downstream service
    agent_service_url: str = "http://agents:8002"
    agent_request_timeout_seconds: int = 150

    # Redis (for rate limiting + session bookkeeping)
    redis_url: str = "redis://redis:6379/1"
    rate_limit_requests_per_minute: int = 60


settings = Settings()
