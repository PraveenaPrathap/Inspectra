from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, HttpUrl
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import GitHubData, Repository, User
from services.auth_service import get_current_user

router = APIRouter()


class RepositorySubmitRequest(BaseModel):
    github_url: HttpUrl

    class Config:
        schema_extra = {
            "example": {
                "github_url": "https://github.com/octo/example"
            }
        }


class RepositoryResponse(BaseModel):
    repository_id: int
    repository_url: str
    repository_name: Optional[str]
    owner_name: Optional[str]
    language: Optional[str] = None
    submitted_date: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "repository_id": 4,
                "repository_url": "https://github.com/octo/example",
                "repository_name": "example",
                "owner_name": "octo",
                "language": "Python",
                "submitted_date": "2026-07-16T20:00:00Z"
            }
        }


@router.post("/submit", response_model=RepositoryResponse)
def submit_repository(request: RepositorySubmitRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    url = str(request.github_url)
    if not url.startswith("https://github.com/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid GitHub URL")

    path_parts = url.removeprefix("https://github.com/").strip("/").split("/")
    if len(path_parts) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub URL must contain owner and repo")

    owner_name, repository_name = path_parts[0], path_parts[1]
    repo = Repository(
        user_id=current_user.user_id,
        repository_url=url,
        repository_name=repository_name,
        owner_name=owner_name,
        language=None,
    )

    # Create a placeholder GitHubData row so analysis can run later.
    repo.github_data = GitHubData()

    db.add(repo)
    db.commit()
    db.refresh(repo)
    return {
        "repository_id": repo.repository_id,
        "repository_url": repo.repository_url,
        "repository_name": repo.repository_name,
        "owner_name": repo.owner_name,
        "language": repo.language,
        "submitted_date": repo.submitted_date.isoformat() if repo.submitted_date else None,
    }


@router.get("/", response_model=List[RepositoryResponse])
def list_repositories(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repos = db.query(Repository).filter(Repository.user_id == current_user.user_id).all()
    return [
        {
            "repository_id": repo.repository_id,
            "repository_url": repo.repository_url,
            "repository_name": repo.repository_name,
            "owner_name": repo.owner_name,
            "language": repo.language,
            "submitted_date": repo.submitted_date.isoformat() if repo.submitted_date else None,
        }
        for repo in repos
    ]
