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
        github_data = SimpleNamespace(total_commits=40, total_contributors=3)
        result = evaluate_contribution(github_data)
        self.assertGreaterEqual(result["score"], 70)
        self.assertIn("level", result)

    def test_parse_github_url(self):
        owner, repo = parse_github_url("https://github.com/octo/repo")
        self.assertEqual((owner, repo), ("octo", "repo"))

    def test_evaluate_security(self):
        github_data = SimpleNamespace(readme_content="readme", total_branches=2, total_contributors=2, file_tree=[{"name": "README.md"}])
        result = evaluate_security(github_data)
        self.assertGreaterEqual(result["score"], 70)


if __name__ == "__main__":
    unittest.main()
