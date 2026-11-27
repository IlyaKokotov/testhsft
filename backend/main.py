import logging
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from .cache import TTLCache
from .config import settings
from .errors import (
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
    UserNotFoundError,
)
from .github_api import GitHubClient
from .logging_config import configure_logging
from .models import UserResponse
from .single_flight import SingleFlight
from .user_service import UserService


configure_logging(settings.log_level)
logger = logging.getLogger(__name__)
cache = TTLCache(
    max_entries=settings.cache_max_entries,
    ttl_seconds=settings.cache_ttl_seconds,
)
single_flight = SingleFlight()
github_client = GitHubClient()
user_service = UserService(
    github_client=github_client,
    cache=cache,
    single_flight=single_flight,
)


@asynccontextmanager
async def lifespan(_app):
    logger.info(
        "application_started environment=%s debug=%s cache_ttl_seconds=%s cache_max_entries=%s github_token=%s",
        settings.environment,
        settings.debug,
        settings.cache_ttl_seconds,
        settings.cache_max_entries,
        "configured" if settings.github_token else "not_configured",
    )
    yield
    github_client.session.close()
    logger.info("application_stopped")


app = FastAPI(
    title="GitHub User Analyzer API",
    version="1.0.0",
    debug=settings.debug,
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def log_request(request: Request, call_next):
    started_at = perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("request_failed method=%s path=%s", request.method, request.url.path)
        raise

    duration_ms = (perf_counter() - started_at) * 1000
    response.headers["X-Process-Time-Ms"] = f"{duration_ms:.1f}"
    logger.info(
        "request_completed method=%s path=%s status=%s duration_ms=%.1f",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


@app.get("/api/user", response_model=UserResponse)
def get_user(username: str):
    """Return a summarized public GitHub profile."""
    try:
        return user_service.get_user(username)
    except InvalidUsernameError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except UserNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except GitHubTimeoutError as error:
        raise HTTPException(status_code=504, detail=str(error)) from error
    except GitHubUnavailableError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
