class UserServiceError(Exception):
    """Base class for errors exposed by the user service."""


class InvalidUsernameError(UserServiceError):
    pass


class UserNotFoundError(UserServiceError):
    pass


class GitHubTimeoutError(UserServiceError):
    pass


class GitHubRateLimitError(UserServiceError):
    pass


class GitHubUnavailableError(UserServiceError):
    pass
