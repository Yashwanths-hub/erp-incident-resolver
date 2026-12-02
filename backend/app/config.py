"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for ERP Incident Resolver."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ERP Incident Resolver (Mini Dodge AI)"
    environment: str = "development"

    # Database
    database_url: str = "sqlite:///./mini_dodge.db"

    # LLM / Anthropic
    anthropic_api_key: str = ""
    agent_model: str = "claude-sonnet-5-5"
    triage_model: str = "claude-haiku-5-5"
    # "auto" uses Anthropic when anthropic_api_key is configured (not placeholder),
    # otherwise falls back to deterministic local mock mode or raises if "anthropic".
    llm_mode: str = "auto"

    # ERP Connector
    erp_connector_type: str = "erpnext"
    erp_base_url: str = "http://localhost:8001"
    erp_read_api_key: str = "read_key_demo"
    erp_read_api_secret: str = "read_secret_demo"
    erp_write_api_key: str = "write_key_demo"
    erp_write_api_secret: str = "write_secret_demo"
    erp_timeout_seconds: float = 10.0

    # Guardrails
    max_tool_calls: int = 8
    agent_timeout_seconds: float = 60.0
    confidence_escalation_threshold: float = 0.6
    max_tokens_per_run: int = 4096
    max_system_managers: int = 2

    # CORS
    backend_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.backend_cors_origins.split(",") if o.strip()]

    @property
    def has_valid_anthropic_key(self) -> bool:
        key = (self.anthropic_api_key or "").strip()
        return bool(key) and key != "your-anthropic-api-key-here"

    @property
    def effective_llm_mode(self) -> str:
        mode = self.llm_mode.lower().strip()
        if mode == "mock":
            return "mock"
        if mode == "anthropic":
            return "anthropic"
        return "anthropic" if self.has_valid_anthropic_key else "mock"


@lru_cache
def get_settings() -> Settings:
    return Settings()
