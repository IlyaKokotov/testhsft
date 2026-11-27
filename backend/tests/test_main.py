import asyncio
import json
import unittest

from backend import main
from backend.errors import (
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
    UserServiceError,
    UserNotFoundError,
)


class FakeService:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def get_user(self, _username):
        if self.error:
            raise self.error
        return self.result


class MainEndpointTests(unittest.TestCase):
    def setUp(self):
        self.original_service = main.user_service

    def tearDown(self):
        main.user_service = self.original_service

    def test_delegates_to_service(self):
        expected = object()
        main.user_service = FakeService(result=expected)

        self.assertIs(main.get_user("octocat"), expected)

    def test_exception_handler_maps_service_errors_to_http_statuses(self):
        cases = [
            (InvalidUsernameError("invalid"), 400),
            (UserNotFoundError("missing"), 404),
            (GitHubTimeoutError("timeout"), 504),
            (GitHubUnavailableError("unavailable"), 502),
        ]
        for error, expected_status in cases:
            with self.subTest(error=type(error).__name__):
                response = asyncio.run(
                    main.handle_user_service_error(None, error)
                )
                self.assertEqual(response.status_code, expected_status)
                self.assertEqual(json.loads(response.body), {"detail": str(error)})

    def test_unknown_service_error_maps_to_internal_server_error(self):
        error = UserServiceError("unexpected")

        response = asyncio.run(main.handle_user_service_error(None, error))

        self.assertEqual(response.status_code, 500)


if __name__ == "__main__":
    unittest.main()
