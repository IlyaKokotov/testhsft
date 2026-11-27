import logging
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .cache import TTLCache
from .config import settings
from .errors import (
    GitHubRateLimitError,
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
    UserServiceError,
    UserNotFoundError,
)
from .github_api import GitHubClient
from .logging_config import configure_logging
from .models import UserResponse
from .user_service import UserService


logger = logging.getLogger(__name__)

ERROR_STATUS_CODES = {
    InvalidUsernameError: 400,
    UserNotFoundError: 404,
    GitHubRateLimitError: 429,
    GitHubTimeoutError: 504,
    GitHubUnavailableError: 502,
}


@asynccontextmanager
async def lifespan(application: FastAPI):
    configure_logging(settings.log_level)
    application.state.user_service = UserService(
        github_client=GitHubClient(),
        cache=TTLCache(
            max_entries=settings.cache_max_entries,
            ttl_seconds=settings.cache_ttl_seconds,
        ),
    )
    logger.info(
        "application_started environment=%s debug=%s cache_ttl_seconds=%s cache_max_entries=%s github_token=%s",
        settings.environment,
        settings.debug,
        settings.cache_ttl_seconds,
        settings.cache_max_entries,
        "configured" if settings.github_token else "not_configured",
    )
    yield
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


@app.exception_handler(UserServiceError)
async def handle_user_service_error(_request: Request, error: UserServiceError):
    return JSONResponse(
        status_code=ERROR_STATUS_CODES.get(type(error), 500),
        content={"detail": str(error)},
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


def get_user_service(request: Request) -> UserService:
    return request.app.state.user_service


@app.get("/api/user", response_model=UserResponse)
def get_user(
    username: str,
    user_service: UserService = Depends(get_user_service),
) -> UserResponse:
    """Return a summarized public GitHub profile."""
    return user_service.get_user(username)
