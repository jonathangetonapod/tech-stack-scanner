"""
Configuration management for Tech Stack Scanner API
"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # API Configuration
    api_key: str = "dev-api-key-change-in-production"
    port: int = 8000
    log_level: str = "info"

    # Database
    database_url: str = "postgresql://scanner:password@localhost:5432/techscanner"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Scanning Configuration
    request_timeout: int = 15
    max_redirects: int = 5
    http_connection_pool_size: int = 500

    # Celery Worker Configuration
    celery_worker_concurrency: int = 20
    celery_worker_prefetch_multiplier: int = 4
    celery_max_tasks_per_child: int = 500

    # Cache Configuration
    cache_ttl_days: int = 30

    # Rate Limiting
    rate_limit_per_minute: int = 60

    # Monitoring
    enable_prometheus: bool = True

    # Playbook Configuration
    playbook_path: str = "data/automation_playbook.json"
    custom_fingerprints_path: str = "data/custom_fingerprints.json"

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()
