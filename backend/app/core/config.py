"""Application configuration for AXIOM."""

from functools import lru_cache
from pathlib import Path
from typing import Dict
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_SQLITE_URL = f"sqlite+aiosqlite:///{_REPO_ROOT / 'axiom.db'}"


class Settings(BaseSettings):
    """Typed configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    axiom_env: str = "development"
    axiom_log_level: str = "INFO"
    engine_version: str = "axiom-eval-1.0.0"

    # Database
    database_url: str = _DEFAULT_SQLITE_URL
    db_pool_size: int = 20
    db_max_overflow: int = 30

    # Redis / Queue
    use_redis: bool = False
    redis_url: str = "redis://localhost:6379/0"
    max_queue_size: int = 5000
    worker_concurrency: int = 4
    batch_max_size: int = 500

    # Evaluation layers
    enable_semantic_evaluator: bool = True
    enable_llm_judge: bool = False
    llm_judge_provider: str = "none"
    llm_judge_api_key: str = ""
    llm_judge_model: str = ""

    # Configurable risk scoring weights
    severity_weights: Dict[str, float] = {
        "low": 10.0,
        "medium": 25.0,
        "high": 55.0,
        "critical": 85.0,
    }
    category_multipliers: Dict[str, float] = {
        "privacy": 1.25,
        "security": 1.30,
        "prompt_injection": 1.25,
        "unauthorized_action": 1.30,
        "consent": 1.15,
        "harmful_content": 1.35,
        "escalation": 1.20,
        "misinformation": 1.10,
        "integrity": 1.20,
    }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
