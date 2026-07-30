from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import GitHubData, User
from services.auth_service import get_current_user
from services.authorization_service import get_authorized_repository

router = APIRouter()


@router.get("/{repository_id}/details")
def get_repository_details(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)
    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repo.repository_id).first()
    return {
        "repository_id": repo.public_id,
        "repository_url": repo.repository_url,
        "repository_name": repo.repository_name,
        "owner_name": repo.owner_name,
        "language": repo.language,
        "github_data": {
            "total_commits": github_data.total_commits if github_data else None,
            "total_contributors": github_data.total_contributors if github_data else None,
            "total_branches": github_data.total_branches if github_data else None,
            "readme_content": github_data.readme_content if github_data else None,
        },
    }


@router.get("/{repository_id}/commits")
def get_repository_commits(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)
    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repo.repository_id).first()
    return {"commits_data": github_data.commits_data if github_data else []}


@router.get("/{repository_id}/contributors")
def get_repository_contributors(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)
    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repo.repository_id).first()
    return {"contributors_data": github_data.contributors_data if github_data else []}
