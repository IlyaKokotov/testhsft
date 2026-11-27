import unittest
from dataclasses import replace

from backend.config import settings
from backend.github_api import GitHubClient, GitHubProtocolError


class FakeResponse:
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code
        self.headers = {}

    def json(self):
        return self._data

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return next(self.responses)


class GitHubClientTests(unittest.TestCase):
    def make_client(self, responses):
        session = FakeSession(responses)
        client_settings = replace(settings, github_base_url="https://example.test")
        return GitHubClient(client_settings, session=session), session

    def test_encodes_username_as_one_path_segment(self):
        client, session = self.make_client([FakeResponse({"login": "x"})])
        client.get_user_data("../../user")

        self.assertEqual(
            session.calls[0][0],
            "https://example.test/users/..%2F..%2Fuser",
        )

    def test_uses_stable_order_and_deduplicates_pages(self):
        first_page = [
            {"id": number, "name": str(number), "html_url": f"/{number}"}
            for number in range(100)
        ]
        second_page = [
            {"id": 99, "name": "duplicate", "html_url": "/duplicate"},
            {"id": 100, "name": "100", "html_url": "/100"},
        ]
        client, session = self.make_client(
            [FakeResponse(first_page), FakeResponse(second_page)]
        )

        repositories = client.get_user_repos("user")

        self.assertEqual(len(repositories), 101)
        self.assertEqual(session.calls[0][1]["params"]["sort"], "full_name")
        self.assertEqual(session.calls[0][1]["params"]["direction"], "asc")

    def test_rejects_malformed_repository_response(self):
        client, _ = self.make_client([FakeResponse({"not": "a list"})])

        with self.assertRaises(GitHubProtocolError):
            client.get_user_repos("user")


if __name__ == "__main__":
    unittest.main()
