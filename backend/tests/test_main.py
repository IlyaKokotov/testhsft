import unittest

from fastapi.testclient import TestClient

from backend import main
from backend.errors import (
    GitHubRateLimitError,
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
    UserNotFoundError,
)


RESULT = {
    "username": "octocat",
    "name": "Octo Cat",
    "followers": 1,
    "repositories": [],
    "most_used_languages": [],
    "technologies": [],
    "avatar_url": "https://example.test/avatar",
    "profile_url": "https://example.test/octocat",
    "messages": {"followers": None, "repositories": "No repositories."},
}


class FakeService:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def get_user(self, _username):
        if self.error:
            raise self.error
        return self.result


class MainEndpointTests(unittest.TestCase):
    def tearDown(self):
        main.app.dependency_overrides.clear()

    def override_service(self, service):
        main.app.dependency_overrides[main.get_user_service] = lambda: service

    def test_routes_request_through_service(self):
        self.override_service(FakeService(result=RESULT))

        with TestClient(main.app) as client:
            response = client.get("/api/user", params={"username": "octocat"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "octocat")
        self.assertIn("X-Process-Time-Ms", response.headers)

    def test_missing_username_returns_422_with_structured_detail(self):
        with TestClient(main.app) as client:
            response = client.get("/api/user")

        self.assertEqual(response.status_code, 422)
        self.assertIsInstance(response.json()["detail"], list)

    def test_cors_preflight_allows_configured_origin(self):
        with TestClient(main.app) as client:
            response = client.options(
                "/api/user",
                headers={
                    "Origin": "http://localhost:4200",
                    "Access-Control-Request-Method": "GET",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"],
            "http://localhost:4200",
        )

    def test_maps_service_errors_to_http_statuses(self):
        cases = [
            (InvalidUsernameError("invalid"), 400),
            (UserNotFoundError("missing"), 404),
            (GitHubRateLimitError("limited"), 429),
            (GitHubTimeoutError("timeout"), 504),
            (GitHubUnavailableError("unavailable"), 502),
        ]
        for error, expected_status in cases:
            with self.subTest(error=type(error).__name__):
                self.override_service(FakeService(error=error))
                with TestClient(main.app) as client:
                    response = client.get(
                        "/api/user", params={"username": "octocat"}
                    )

                self.assertEqual(response.status_code, expected_status)
                self.assertEqual(response.json(), {"detail": str(error)})


if __name__ == "__main__":
    unittest.main()
