import pathlib
import sys
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from services.code_quality_service import evaluate_code_quality
from services.contribution_service import evaluate_contribution
from services.explanation_service import compare_explanation
from services.report_service import build_report_content, build_report_summary
from services.github_service import parse_github_url
from services.security_service import evaluate_security
from services.scoring_service import calculate_final_score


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

    def test_explanation_comparison_is_advisory_and_evidence_based(self):
        snapshot = SimpleNamespace(
            readme_text="A Python task manager with authentication.",
            github_metadata={"description": "Task management application"},
            file_tree={"entries": [{"path": "src/tasks.py"}]},
            languages={"Python": 100},
            commits=[],
        )
        result = compare_explanation("This Python task manager has authentication. It is perfectly secure.", snapshot)

        self.assertEqual(result["results"][0]["status"], "supported")
        self.assertEqual(result["results"][1]["status"], "cannot_verify")

    def test_report_content_is_bound_to_analysis_and_snapshot(self):
        repository = SimpleNamespace(
            repository_url="https://github.com/example/project",
            repository_name="project",
            owner_name="example",
            default_branch="main",
        )
        snapshot = SimpleNamespace(
            commit_sha="a" * 40,
            default_branch="main",
            collected_at=datetime(2026, 10, 5, tzinfo=timezone.utc),
        )
        analysis = SimpleNamespace(
            final_score=82, contribution_score=80, code_quality_score=85,
            security_score=78, risk_level="Medium",
            findings=[SimpleNamespace(finding_id=1, severity="medium", category="security", title="Check config", description="Review settings", recommendation="Use environment variables")],
        )
        content = build_report_content(repository, analysis, snapshot, None)

        self.assertEqual(content["evidence"]["commit_sha"], "a" * 40)
        self.assertEqual(content["scores"]["final"], 82.0)
        self.assertEqual(content["recommendations"], ["Use environment variables"])
        self.assertIn("82.0/100", build_report_summary(content))

    def test_evaluate_security(self):
        github_data = SimpleNamespace(
            file_tree={
                "entries": [
                    {"path": ".env", "type": "blob", "size": 20},
                    {"path": "src/settings.py", "type": "blob", "size": 100},
                ]
            },
            source_files=[
                {
                    "path": "src/settings.py",
                    "language": "Python",
                    "content": "API_KEY = '<redacted-sensitive-value>'\nDEBUG = True\n",
                }
            ],
            coverage={},
        )
        result = evaluate_security(github_data)
        self.assertLess(result["score"], 100)
        self.assertIn("Possible hard-coded credential detected", {item["title"] for item in result["findings"]})
        self.assertNotIn("API_KEY", " ".join(item["description"] for item in result["findings"]))

    def test_evaluate_security_detects_private_key_and_unsafe_cors(self):
        github_data = SimpleNamespace(
            file_tree={"entries": [{"path": "deploy/server.pem", "type": "blob", "size": 10}]},
            source_files=[
                {
                    "path": "src/config.ts",
                    "language": "TypeScript",
                    "content": "const cors = 'Access-Control-Allow-Origin: *';\nconst api = 'http://example.com';\n",
                }
            ],
            coverage={},
        )
        result = evaluate_security(github_data)

        titles = {item["title"] for item in result["findings"]}
        self.assertIn("Possible private-key material detected", titles)
        self.assertIn("Wildcard CORS configuration detected", titles)
        self.assertIn("Non-local HTTP URL detected", titles)

    def test_final_score_uses_approved_weights(self):
        result = calculate_final_score(80, 70, 90)

        self.assertEqual(result["final_score"], 79.0)
        self.assertEqual(result["risk_level"], "Medium")
        self.assertEqual(result["weighted_points"], {
            "contribution": 24.0,
            "code_quality": 28.0,
            "security": 27.0,
        })

    def test_critical_security_finding_overrides_final_risk_level(self):
        result = calculate_final_score(
            95,
            95,
            90,
            [{"severity": "critical"}],
        )

        self.assertGreaterEqual(result["final_score"], 90)
        self.assertEqual(result["risk_level"], "Critical")
        self.assertTrue(result["critical_security_override"])


if __name__ == "__main__":
    unittest.main()
