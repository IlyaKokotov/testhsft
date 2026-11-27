import unittest

from backend.cache import TTLCache
from backend.errors import InvalidUsernameError, UserNotFoundError
from backend.single_flight import SingleFlight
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
    def __init__(self, profile=PROFILE, repositories=None):
        self.profile = profile
        self.repositories = repositories
        self.profile_calls = 0

    def get_user_data(self, _username):
        self.profile_calls += 1
        return self.profile

    def get_user_repos(self, _username):
        return self.repositories


class UserServiceTests(unittest.TestCase):
    def make_service(self, client):
        return UserService(
            github_client=client,
            cache=TTLCache(max_entries=10, ttl_seconds=60),
            single_flight=SingleFlight(),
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


if __name__ == "__main__":
    unittest.main()
