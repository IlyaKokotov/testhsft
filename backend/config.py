import os
from dataclasses import dataclass
from typing import List, Optional


def _split_csv(value):
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    environment: str
    debug: bool
    log_level: str
    github_base_url: str
    github_api_version: str
    github_token: Optional[str]
    github_timeout_seconds: float
    cache_ttl_seconds: int
    cache_max_entries: int
    github_max_concurrent_requests: int
    cors_origins: List[str]


def load_settings():
    environment = os.getenv("APP_ENV", "development").lower()
    if environment not in {"development", "production"}:
        raise ValueError("APP_ENV must be either 'development' or 'production'.")

    debug = environment == "development"
    default_origins = "http://localhost:4200,http://127.0.0.1:4200"

    timeout = float(os.getenv("GITHUB_TIMEOUT_SECONDS", "10"))
    cache_ttl = int(os.getenv("CACHE_TTL_SECONDS", "60"))
    cache_max_entries = int(os.getenv("CACHE_MAX_ENTRIES", "256"))
    max_concurrent_requests = int(
        os.getenv("GITHUB_MAX_CONCURRENT_REQUESTS", "8")
    )
    if timeout <= 0:
        raise ValueError("GITHUB_TIMEOUT_SECONDS must be greater than zero.")
    if cache_ttl < 0:
        raise ValueError("CACHE_TTL_SECONDS cannot be negative.")
    if cache_max_entries <= 0:
        raise ValueError("CACHE_MAX_ENTRIES must be greater than zero.")
    if max_concurrent_requests <= 0:
        raise ValueError("GITHUB_MAX_CONCURRENT_REQUESTS must be greater than zero.")

    return Settings(
        environment=environment,
        debug=debug,
        log_level=os.getenv("LOG_LEVEL", "DEBUG" if debug else "INFO").upper(),
        github_base_url=os.getenv("GITHUB_BASE_URL", "https://api.github.com").rstrip("/"),
        github_api_version=os.getenv("GITHUB_API_VERSION", "2022-11-28"),
        github_token=os.getenv("GITHUB_TOKEN") or None,
        github_timeout_seconds=timeout,
        cache_ttl_seconds=cache_ttl,
        cache_max_entries=cache_max_entries,
        github_max_concurrent_requests=max_concurrent_requests,
        cors_origins=_split_csv(os.getenv("CORS_ORIGINS", default_origins)),
    )


settings = load_settings()
