import unittest

from backend.github_user import GitHubUser


class GitHubUserTests(unittest.TestCase):
    def test_reports_all_languages_tied_for_most_used(self):
        user = GitHubUser(
            "octocat",
            repositories=[
                {"language": "Python"},
                {"language": "TypeScript"},
                {"language": None},
            ],
        )

        self.assertEqual(user.get_most_used_languages(), ["Python", "TypeScript"])
        self.assertEqual(user.get_technologies(), ["Python", "TypeScript"])

    def test_zero_counts_produce_user_messages(self):
        messages = GitHubUser("octocat").to_dict()["messages"]

        self.assertIn("does not have followers", messages["followers"])
        self.assertIn("does not have public repositories", messages["repositories"])


if __name__ == "__main__":
    unittest.main()
