from collections import Counter
from typing import Any


class GitHubUser:
    def __init__(
        self,
        username: str,
        followers: int = 0,
        repositories: list[dict[str, Any]] | None = None,
    ) -> None:
        self.username = username
        self.followers = followers
        self.repositories = repositories or []

    def get_most_used_languages(self) -> list[str]:
        """Return every primary language tied for the highest repository count."""
        languages = [
            repository["language"]
            for repository in self.repositories
            if repository.get("language")
        ]
        if not languages:
            return []

        counts = Counter(languages)
        highest_count = max(counts.values())
        return sorted(
            language for language, count in counts.items() if count == highest_count
        )

    def get_technologies(self) -> list[str]:
        """Return all unique primary repository languages in alphabetical order."""
        return sorted(
            {
                repository["language"]
                for repository in self.repositories
                if repository.get("language")
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "username": self.username,
            "followers": self.followers,
            "repositories": self.repositories,
            "most_used_languages": self.get_most_used_languages(),
            "technologies": self.get_technologies(),
            "messages": {
                "followers": (
                    None if self.followers else "This user does not have followers yet."
                ),
                "repositories": (
                    None
                    if self.repositories
                    else "This user does not have public repositories yet."
                ),
            },
        }
