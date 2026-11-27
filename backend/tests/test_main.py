import unittest

from fastapi import HTTPException

from backend import main
from backend.errors import (
    GitHubTimeoutError,
    GitHubUnavailableError,
    InvalidUsernameError,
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

    def test_maps_service_errors_to_http_statuses(self):
        cases = [
            (InvalidUsernameError("invalid"), 400),
            (UserNotFoundError("missing"), 404),
            (GitHubTimeoutError("timeout"), 504),
            (GitHubUnavailableError("unavailable"), 502),
        ]
        for error, expected_status in cases:
            with self.subTest(error=type(error).__name__):
                main.user_service = FakeService(error=error)
                with self.assertRaises(HTTPException) as raised:
                    main.get_user("octocat")
                self.assertEqual(raised.exception.status_code, expected_status)
                self.assertEqual(raised.exception.detail, str(error))


if __name__ == "__main__":
    unittest.main()
