import logging
import re

import requests
from pydantic import ValidationError

from .errors import (
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
    UserNotFoundError,
)
from .github_user import GitHubUser
from .models import GitHubProfile, Repository, UserResponse


logger = logging.getLogger(__name__)
USERNAME_PATTERN = re.compile(r"^(?!-)(?!.*--)[A-Za-z0-9-]{1,39}(?<!-)$")


class UserService:
    def __init__(self, *, github_client, cache, single_flight):
        self.github_client = github_client
        self.cache = cache
        self.single_flight = single_flight

    def get_user(self, username):
        username = self._validate_username(username)
        key = username.lower()

        cached_result = self._get_cached_user(key, username)
        if cached_result is not None:
            return cached_result

        with self.single_flight.acquire(key):
            cached_result = self._get_cached_user(key, username)
            if cached_result is not None:
                return cached_result

            result = self._load_user(username)
            self.cache.set(key, result)
            return result

    @staticmethod
    def _validate_username(username):
        username = username.strip()
        if not username:
            raise InvalidUsernameError("GitHub username is required.")
        if not USERNAME_PATTERN.fullmatch(username):
            raise InvalidUsernameError(
                "GitHub usernames may contain only Latin letters, numbers, and single hyphens."
            )
        return username

    def _get_cached_user(self, key, username):
        cached = self.cache.get(key)
        if cached is not None:
            logger.debug("cache_hit resource=user username=%s", username)
        return cached

    def _load_user(self, username):
        try:
            raw_profile = self.github_client.get_user_data(username)
            if raw_profile is None:
                raise UserNotFoundError("GitHub user was not found.")

            profile = GitHubProfile.model_validate(raw_profile)
            raw_repositories = (
                self.github_client.get_user_repos(username)
                if profile.public_repos > 0
                else []
            )
            if raw_repositories is None:
                raise UserNotFoundError("GitHub user was not found.")

            repositories = [
                Repository.model_validate(repository).model_dump()
                for repository in raw_repositories
            ]
        except requests.Timeout as error:
            raise GitHubTimeoutError("GitHub did not respond in time.") from error
        except (requests.RequestException, ValidationError) as error:
            raise GitHubUnavailableError(
                "Could not retrieve valid data from GitHub."
            ) from error

        logger.info(
            "github_data_received username=%s followers=%s public_repos=%s repositories_received=%s",
            profile.login,
            profile.followers,
            profile.public_repos,
            len(repositories),
        )
        return self._build_response(profile, repositories)

    @staticmethod
    def _build_response(profile, repositories):
        user = GitHubUser(
            username=profile.login,
            followers=profile.followers,
            repositories=repositories,
        )
        result = user.to_dict()
        result.update(
            {
                "name": profile.name,
                "avatar_url": profile.avatar_url,
                "profile_url": profile.html_url,
            }
        )
        return UserResponse.model_validate(result)
