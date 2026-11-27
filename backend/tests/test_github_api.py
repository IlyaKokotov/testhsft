import unittest
from dataclasses import replace

import requests

from backend.config import settings
from backend.errors import GitHubRateLimitError
from backend.github_api import GitHubClient, GitHubProtocolError


class FakeResponse:
    def __init__(self, data, status_code=200, headers=None, json_error=None):
        self._data = data
        self.status_code = status_code
        self.headers = headers or {}
        self.json_error = json_error

    def json(self):
        if self.json_error:
            raise self.json_error
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)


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

    def test_maps_github_rate_limit_responses(self):
        responses = [
            FakeResponse({}, status_code=429),
            FakeResponse(
                {},
                status_code=403,
                headers={"X-RateLimit-Remaining": "0"},
            ),
        ]
        for response in responses:
            with self.subTest(status=response.status_code):
                client, _ = self.make_client([response])
                with self.assertRaisesRegex(GitHubRateLimitError, "rate limit"):
                    client.get_user_data("octocat")

    def test_non_rate_limit_http_error_is_preserved(self):
        client, _ = self.make_client([FakeResponse({}, status_code=500)])

        with self.assertRaises(requests.HTTPError):
            client.get_user_data("octocat")

    def test_rejects_invalid_json_profile(self):
        client, _ = self.make_client(
            [FakeResponse(None, json_error=ValueError("invalid json"))]
        )

        with self.assertRaises(GitHubProtocolError):
            client.get_user_data("octocat")

    def test_limits_repository_pagination(self):
        page = [
            {"id": number, "name": str(number), "html_url": f"https://x.test/{number}"}
            for number in range(100)
        ]
        client, session = self.make_client([FakeResponse(page)])
        client.settings = replace(client.settings, github_max_repository_pages=1)

        repositories = client.get_user_repos("octocat")

        self.assertEqual(len(repositories), 100)
        self.assertEqual(len(session.calls), 1)


if __name__ == "__main__":
    unittest.main()
