import pathlib
import sys
import unittest
from types import SimpleNamespace

SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from services.code_quality_service import evaluate_code_quality
from services.contribution_service import evaluate_contribution
from services.github_service import parse_github_url
from services.security_service import evaluate_security


class ServiceLayerTests(unittest.TestCase):
    def test_evaluate_code_quality(self):
        github_data = SimpleNamespace(readme_content="A detailed README", total_branches=3, file_tree=[{"name": "app.py"}])
        result = evaluate_code_quality(github_data)
        self.assertGreaterEqual(result["score"], 70)
        self.assertIn("score", result)

    def test_evaluate_contribution(self):
        github_data = SimpleNamespace(
            commits=[
                {
                    "message": "Add authentication endpoint",
                    "authored_at": "2026-07-01T10:00:00Z",
                    "author_login": "octo",
                    "parent_shas": ["a"],
                },
                {
                    "message": "Add repository validation",
                    "authored_at": "2026-07-08T10:00:00Z",
                    "author_login": "octo",
                    "parent_shas": ["b"],
                },
                {
                    "message": "Document repository workflow",
                    "authored_at": "2026-07-15T10:00:00Z",
                    "author_login": "octo",
                    "parent_shas": ["c"],
                },
            ],
            contributors=[{"login": "octo"}, {"login": "reviewer"}],
            branches=[{"name": "main"}, {"name": "feature/auth"}],
            pull_requests=[{"merged_at": "2026-07-16T10:00:00Z"}],
            coverage={},
        )
        result = evaluate_contribution(github_data)
        self.assertGreaterEqual(result["score"], 50)
        self.assertIn("level", result)
        self.assertEqual(result["metrics"]["active_days"], 3)

    def test_evaluate_contribution_flags_concentrated_generic_activity(self):
        github_data = SimpleNamespace(
            commits=[
                {
                    "message": "update",
                    "authored_at": "2026-07-30T10:00:00Z",
                    "parent_shas": ["a"],
                }
                for _ in range(5)
            ],
            contributors=[],
            branches=[{"name": "main"}],
            pull_requests=[],
            coverage={"commits_truncated": True},
        )
        result = evaluate_contribution(github_data)

        titles = {finding["title"] for finding in result["findings"]}
        self.assertIn("Commits concentrated on one day", titles)
        self.assertIn("Many commit messages are not descriptive", titles)
        self.assertIn(
            "Commit collection reached the configured page limit.",
            result["limitations"],
        )

    def test_parse_github_url(self):
        owner, repo = parse_github_url("https://github.com/octo/repo")
        self.assertEqual((owner, repo), ("octo", "repo"))

    def test_evaluate_security(self):
        github_data = SimpleNamespace(readme_content="readme", total_branches=2, total_contributors=2, file_tree=[{"name": "README.md"}])
        result = evaluate_security(github_data)
        self.assertGreaterEqual(result["score"], 70)


if __name__ == "__main__":
    unittest.main()
