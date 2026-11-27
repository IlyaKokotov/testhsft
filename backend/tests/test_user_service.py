import unittest

import requests

from backend.cache import TTLCache
from backend.errors import (
    GitHubRateLimitError,
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
    UserNotFoundError,
)
from backend.user_service import UserService


PROFILE = {
    "login": "octocat",
    "followers": 10,
    "public_repos": 1,
    "name": "Octo Cat",
    "avatar_url": "https://example.test/avatar",
    "html_url": "https://example.test/octocat",
}


class FakeClient:
    def __init__(self, profile=PROFILE, repositories=None, error=None):
        self.profile = profile
        self.repositories = repositories
        self.profile_calls = 0
        self.error = error

    def get_user_data(self, _username):
        self.profile_calls += 1
        if self.error:
            raise self.error
        return self.profile

    def get_user_repos(self, _username):
        return self.repositories


class UserServiceTests(unittest.TestCase):
    def make_service(self, client):
        return UserService(
            github_client=client,
            cache=TTLCache(max_entries=10, ttl_seconds=60),
        )

    def test_rejects_path_traversal_before_calling_github(self):
        client = FakeClient()
        service = self.make_service(client)

        with self.assertRaises(InvalidUsernameError):
            service.get_user("../../user")

        self.assertEqual(client.profile_calls, 0)

    def test_rejects_cyrillic_before_calling_github(self):
        client = FakeClient()
        service = self.make_service(client)

        with self.assertRaisesRegex(InvalidUsernameError, "Latin letters"):
            service.get_user("илья")

        self.assertEqual(client.profile_calls, 0)

    def test_repository_404_is_exposed_as_not_found(self):
        service = self.make_service(FakeClient(repositories=None))

        with self.assertRaises(UserNotFoundError):
            service.get_user("octocat")

    def test_returns_validated_response_and_caches_it(self):
        repositories = [
            {"name": "repo", "language": "Python", "url": "https://example.test/repo"}
        ]
        client = FakeClient(repositories=repositories)
        service = self.make_service(client)

        first = service.get_user("octocat")
        second = service.get_user("OCTOCAT")

        self.assertEqual(first.username, "octocat")
        self.assertEqual(first.technologies, ["Python"])
        self.assertIs(first, second)
        self.assertEqual(client.profile_calls, 1)

    def test_preserves_rate_limit_error(self):
        service = self.make_service(
            FakeClient(error=GitHubRateLimitError("rate limited"))
        )

        with self.assertRaises(GitHubRateLimitError):
            service.get_user("octocat")

    def test_maps_timeout_to_timeout_error(self):
        service = self.make_service(FakeClient(error=requests.Timeout()))

        with self.assertRaises(GitHubTimeoutError):
            service.get_user("octocat")

    def test_maps_request_failure_to_unavailable(self):
        service = self.make_service(FakeClient(error=requests.RequestException()))

        with self.assertRaises(GitHubUnavailableError):
            service.get_user("octocat")

    def test_maps_invalid_profile_to_unavailable(self):
        service = self.make_service(FakeClient(profile={"login": "octocat"}))

        with self.assertRaises(GitHubUnavailableError):
            service.get_user("octocat")

    def test_maps_invalid_repository_to_unavailable(self):
        service = self.make_service(
            FakeClient(repositories=[{"name": "repo", "language": "Python"}])
        )

        with self.assertRaises(GitHubUnavailableError):
            service.get_user("octocat")


if __name__ == "__main__":
    unittest.main()
