import logging
from time import perf_counter
from typing import Any, Protocol
from urllib.parse import quote

import requests

from .config import Settings, settings
from .errors import GitHubRateLimitError


logger = logging.getLogger(__name__)


class GitHubProtocolError(requests.RequestException):
    """GitHub returned a successful response with an unexpected shape."""


class HttpClient(Protocol):
    def get(self, url: str, **kwargs: Any) -> requests.Response: ...


def _headers(client_settings: Settings) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": client_settings.github_api_version,
    }
    if client_settings.github_token:
        headers["Authorization"] = f"Bearer {client_settings.github_token}"
    return headers


class GitHubClient:
    def __init__(
        self,
        client_settings: Settings = settings,
        session: HttpClient | None = None,
    ) -> None:
        self.settings = client_settings
        self._http = session or requests

    def _get(
        self,
        endpoint: str,
        *,
        operation: str,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        started_at = perf_counter()
        try:
            response = self._http.get(
                f"{self.settings.github_base_url}{endpoint}",
                headers=_headers(self.settings),
                params=params,
                timeout=self.settings.github_timeout_seconds,
            )
        except requests.RequestException as error:
            logger.warning(
                "github_request operation=%s duration_ms=%.1f outcome=error error_type=%s",
                operation,
                (perf_counter() - started_at) * 1000,
                type(error).__name__,
            )
            raise

        logger.info(
            "github_request operation=%s status=%s duration_ms=%.1f rate_remaining=%s",
            operation,
            response.status_code,
            (perf_counter() - started_at) * 1000,
            response.headers.get("X-RateLimit-Remaining", "unknown"),
        )
        return response

    @staticmethod
    def _raise_for_status(response: requests.Response) -> None:
        rate_limit_exhausted = (
            response.status_code == 429
            or response.status_code == 403
            and response.headers.get("X-RateLimit-Remaining") == "0"
        )
        if rate_limit_exhausted:
            raise GitHubRateLimitError(
                "GitHub API rate limit exceeded. Please try again later."
            )
        response.raise_for_status()

    @staticmethod
    def _parse_json(response: requests.Response, resource: str) -> Any:
        try:
            return response.json()
        except ValueError as error:
            raise GitHubProtocolError(
                f"GitHub {resource} response was not valid JSON."
            ) from error

    def get_user_data(self, username: str) -> dict[str, Any] | None:
        safe_username = quote(username, safe="")
        response = self._get(f"/users/{safe_username}", operation="get_user")
        if response.status_code == 404:
            return None
        self._raise_for_status(response)
        data = self._parse_json(response, "profile")
        if not isinstance(data, dict):
            raise GitHubProtocolError("GitHub profile response was not an object.")
        return data

    def get_user_repos(self, username: str) -> list[dict[str, Any]] | None:
        """Return all public repositories with their primary language."""
        safe_username = quote(username, safe="")
        repositories: list[dict[str, Any]] = []
        seen_repository_ids: set[int] = set()
        page = 1

        while page <= self.settings.github_max_repository_pages:
            response = self._get(
                f"/users/{safe_username}/repos",
                operation="get_user_repositories",
                params={
                    "per_page": 100,
                    "page": page,
                    "sort": "full_name",
                    "direction": "asc",
                },
            )
            if response.status_code == 404:
                return None
            self._raise_for_status(response)
            page_data = self._parse_json(response, "repositories")
            if not isinstance(page_data, list):
                raise GitHubProtocolError(
                    "GitHub repositories response was not an array."
                )

            for repository in page_data:
                if not isinstance(repository, dict):
                    raise GitHubProtocolError("GitHub repository was not an object.")
                try:
                    repository_id = repository["id"]
                    name = repository["name"]
                    url = repository["html_url"]
                except KeyError as error:
                    raise GitHubProtocolError(
                        f"GitHub repository omitted {error.args[0]}."
                    ) from error
                if repository_id in seen_repository_ids:
                    continue
                seen_repository_ids.add(repository_id)
                repositories.append(
                    {
                        "name": name,
                        "language": repository.get("language"),
                        "url": url,
                    }
                )

            if len(page_data) < 100:
                break
            page += 1

        if page > self.settings.github_max_repository_pages and len(page_data) == 100:
            logger.warning(
                "github_repository_pagination_truncated username=%s max_pages=%s",
                username,
                self.settings.github_max_repository_pages,
            )

        return repositories
