import unittest
from unittest.mock import patch

from backend.config import load_settings


class SettingsTests(unittest.TestCase):
    def test_loads_repository_page_limit(self):
        with patch.dict(
            "os.environ", {"GITHUB_MAX_REPOSITORY_PAGES": "3"}, clear=True
        ):
            settings = load_settings()

        self.assertEqual(settings.github_max_repository_pages, 3)

    def test_rejects_non_positive_repository_page_limit(self):
        with patch.dict(
            "os.environ", {"GITHUB_MAX_REPOSITORY_PAGES": "0"}, clear=True
        ):
            with self.assertRaisesRegex(ValueError, "greater than zero"):
                load_settings()


if __name__ == "__main__":
    unittest.main()
