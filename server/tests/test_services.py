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
        github_data = SimpleNamespace(
            readme_text="A detailed README with setup instructions. " * 10,
            file_tree={
                "entries": [
                    {"path": "src/app.py", "type": "blob", "size": 100},
                    {"path": "tests/test_app.py", "type": "blob", "size": 100},
                    {"path": "README.md", "type": "blob", "size": 100},
                    {"path": ".gitignore", "type": "blob", "size": 100},
                    {"path": "requirements.txt", "type": "blob", "size": 100},
                ]
            },
            coverage={},
        )
        result = evaluate_code_quality(github_data)
        self.assertGreaterEqual(result["score"], 70)
        self.assertIn("score", result)
        self.assertEqual(result["metrics"]["test_files"], 1)

    def test_evaluate_code_quality_reports_missing_project_hygiene(self):
        github_data = SimpleNamespace(
            readme_text=None,
            file_tree={"entries": [{"path": "app.py", "type": "blob", "size": 10}]},
            coverage={"tree_truncated": True},
        )
        result = evaluate_code_quality(github_data)

        titles = {finding["title"] for finding in result["findings"]}
        self.assertIn("README is missing", titles)
        self.assertIn("No test files detected", titles)
        self.assertIn(".gitignore is missing", titles)
        self.assertIn("truncated", " ".join(result["limitations"]).lower())

    def test_evaluate_code_quality_scans_supported_source_file_patterns(self):
        github_data = SimpleNamespace(
            readme_text="# Project\n" * 100,
            file_tree={
                "entries": [
                    {"path": "src/app.py", "type": "blob", "size": 100},
                    {"path": "src/web.ts", "type": "blob", "size": 100},
                    {"path": "tests/test_app.py", "type": "blob", "size": 100},
                    {"path": "README.md", "type": "blob", "size": 100},
                    {"path": ".gitignore", "type": "blob", "size": 100},
                    {"path": "package.json", "type": "blob", "size": 100},
                ]
            },
            source_files=[
                {
                    "path": "src/app.py",
                    "language": "Python",
                    "content": "try:\n    run()\nexcept:\n    pass\n",
                },
                {
                    "path": "src/web.ts",
                    "language": "TypeScript",
                    "content": "const value: any = 1;\nconsole.log(value);\n",
                },
            ],
            coverage={},
        )
        result = evaluate_code_quality(github_data)

        titles = {finding["title"] for finding in result["findings"]}
        self.assertIn("Bare Python exception handlers detected", titles)
        self.assertIn("JavaScript or TypeScript debug logging detected", titles)
        self.assertIn("TypeScript any types detected", titles)
        self.assertEqual(result["metrics"]["source_files_scanned"], 2)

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
