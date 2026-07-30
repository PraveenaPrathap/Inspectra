from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError

from app.database import Base, SessionLocal, engine
from app.models import AnalysisResult, Finding, GitHubData, Report, Repository, User

# Use pbkdf2_sha256 to avoid bcrypt backend compatibility issues in this environment.
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def seed_database() -> None:
    Base.metadata.create_all(engine)

    db = SessionLocal()
    try:
        if db.query(User).filter_by(email="admin@inspectra.local").first():
            print("Seed data already exists. Skipping seeding.")
            return

        admin = User(
            name="Inspectra Admin",
            email="admin@inspectra.local",
            password_hash=get_password_hash("AdminPass123!"),
            role="administrator",
        )

        reviewer = User(
            name="Quality Reviewer",
            email="reviewer@inspectra.local",
            password_hash=get_password_hash("ReviewerPass123!"),
            role="reviewer",
        )

        developer = User(
            name="Student Developer",
            email="student@inspectra.local",
            password_hash=get_password_hash("StudentPass123!"),
            role="developer",
        )

        repository = Repository(
            owner=developer,
            repository_url="https://github.com/example/inspectra-sample",
            repository_name="inspectra-sample",
            owner_name="example",
            language="Python",
        )

        github_data = GitHubData(
            repository=repository,
            total_commits=42,
            total_contributors=3,
            total_branches=2,
            commits_data=[
                {"author": "student", "date": "2026-07-01", "message": "Initial commit"},
                {"author": "student", "date": "2026-07-03", "message": "Add analysis service"},
            ],
            contributors_data=[
                {"name": "student", "commits": 37},
                {"name": "mentor", "commits": 3},
                {"name": "reviewer", "commits": 2},
            ],
            branches_data=[
                {"name": "main", "protected": True},
                {"name": "feature/improve-security", "protected": False},
            ],
            readme_content="This sample repository contains the Inspectra mid-evaluation demo.",
            file_tree={
                "app.py": {"size": 1342},
                "requirements.txt": {"size": 312},
                "README.md": {"size": 824},
            },
        )

        analysis_result = AnalysisResult(
            repository=repository,
            contribution_score=85.0,
            code_quality_score=72.5,
            security_score=91.0,
            final_score=82.8,
            risk_level="Low",
        )

        finding_1 = Finding(
            analysis_result=analysis_result,
            category="Security",
            severity="High",
            title="Hard-coded secret detected",
            description="A secret value was found in the source code. This can expose sensitive credentials.",
            recommendation="Remove the secret from source code and store it in environment variables or a secrets manager.",
        )

        finding_2 = Finding(
            analysis_result=analysis_result,
            category="Quality",
            severity="Medium",
            title="Missing test coverage",
            description="Several core modules do not have automated tests.",
            recommendation="Add unit and integration tests for the most important project components.",
        )

        report = Report(
            repository=repository,
            report_title="Inspectra Mid Evaluation Report",
            summary=(
                "This verification report summarizes repository analysis results, security findings, "
                "and recommended next steps for the Inspectra mid-evaluation sample project."
            ),
        )

        db.add_all([admin, reviewer, developer, repository, github_data, analysis_result, finding_1, finding_2, report])
        db.commit()
        print("Seed data inserted successfully.")
    except IntegrityError as exc:
        db.rollback()
        print("Seed data insertion failed because of an integrity error:", exc)
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
