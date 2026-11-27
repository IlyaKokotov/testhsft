import logging
from threading import BoundedSemaphore
from time import perf_counter
from urllib.parse import quote

import requests

from .config import Settings, settings


logger = logging.getLogger(__name__)


class GitHubProtocolError(requests.RequestException):
    """GitHub returned a successful response with an unexpected shape."""


def _headers(client_settings):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": client_settings.github_api_version,
    }
    if client_settings.github_token:
        headers["Authorization"] = f"Bearer {client_settings.github_token}"
    return headers


class GitHubClient:
    def __init__(self, client_settings: Settings = settings, session=None):
        self.settings = client_settings
        self.session = session or requests.Session()
        self._request_slots = BoundedSemaphore(
            client_settings.github_max_concurrent_requests
        )

    def _get(self, endpoint, *, operation, params=None):
        started_at = perf_counter()
        try:
            with self._request_slots:
                response = self.session.get(
                    f"{self.settings.github_base_url}{endpoint}",
                    headers=_headers(self.settings),
                    params=params,
                    timeout=self.settings.github_timeout_seconds,
                )
        except requests.RequestException:
            logger.exception(
                "github_request operation=%s duration_ms=%.1f outcome=error",
                operation,
                (perf_counter() - started_at) * 1000,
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

    def get_user_data(self, username):
        safe_username = quote(username, safe="")
        response = self._get(f"/users/{safe_username}", operation="get_user")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise GitHubProtocolError("GitHub profile response was not an object.")
        return data

    def get_user_repos(self, username):
        """Return all public repositories with their primary language."""
        safe_username = quote(username, safe="")
        repositories = []
        seen_repository_ids = set()
        page = 1

        while True:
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
            response.raise_for_status()
            page_data = response.json()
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

        return repositories
