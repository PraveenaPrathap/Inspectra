import pathlib
import sys
from types import SimpleNamespace


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from services.ai_insight_service import build_evidence_context


def test_ai_context_is_allow_listed_and_excludes_source_and_readme():
    repository = SimpleNamespace(
        repository_name="demo-repo",
        owner_name="demo-owner",
        language="Python",
        default_branch="main",
    )
    analysis = SimpleNamespace(
        final_score=80,
        contribution_score=75,
        code_quality_score=85,
        security_score=90,
        risk_level="low",
        findings=[
            SimpleNamespace(
                finding_id=1,
                category="code_quality",
                severity="medium",
                title="README is missing",
                description="A README was not found.",
                recommendation="Add a README.",
            )
        ],
    )
    snapshot = SimpleNamespace(
        commit_sha="a" * 40,
        default_branch="main",
        languages={"Python": 100},
        commits=[{"message": "safe metadata only"}],
        contributors=[{"login": "person"}],
        branches=[{"name": "main"}],
        pull_requests=[],
        readme_text="PRIVATE README CONTENT MUST NOT LEAVE INSPECTRA",
        source_files=[{"content": "API_KEY=secret"}],
    )

    context = build_evidence_context(repository, analysis, snapshot)
    rendered = str(context)

    assert context["repository"]["commit_sha"] == "a" * 12
    assert context["evidence_counts"]["commits"] == 1
    assert "PRIVATE README CONTENT" not in rendered
    assert "API_KEY=secret" not in rendered
