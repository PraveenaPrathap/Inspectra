from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import GitHubData, Repository, User
from services.auth_service import get_current_user

router = APIRouter()


class GitHubDataResponse(BaseModel):
    total_commits: Optional[int]
    total_contributors: Optional[int]
    total_branches: Optional[int]
    readme_content: Optional[str]

    class Config:
        schema_extra = {
            "example": {
                "total_commits": 42,
                "total_contributors": 3,
                "total_branches": 2,
                "readme_content": "This repository includes a full README file."
            }
        }


class RepositoryDetailsResponse(BaseModel):
    repository_id: int
    repository_url: str
    repository_name: Optional[str]
    owner_name: Optional[str]
    language: Optional[str]
    github_data: GitHubDataResponse

    class Config:
        schema_extra = {
            "example": {
                "repository_id": 4,
                "repository_url": "https://github.com/octo/example",
                "repository_name": "example",
                "owner_name": "octo",
                "language": "Python",
                "github_data": {
                    "total_commits": 42,
                    "total_contributors": 3,
                    "total_branches": 2,
                    "readme_content": "This repository includes a full README file."
                }
            }
        }


class CommitsResponse(BaseModel):
    commits_data: List[Any]

    class Config:
        schema_extra = {
            "example": {
                "commits_data": [
                    {"sha": "abc123", "message": "Fix bug", "author": "bob"}
                ]
            }
        }


class ContributorsResponse(BaseModel):
    contributors_data: List[Any]

    class Config:
        schema_extra = {
            "example": {
                "contributors_data": [
                    {"name": "bob", "commits": 10}
                ]
            }
        }



def get_repository(repository_id: int, db: Session) -> Repository:
    repo = db.query(Repository).filter(Repository.repository_id == repository_id).first()
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repo


@router.get("/{repository_id}/details", response_model=RepositoryDetailsResponse)
def get_repository_details(repository_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_repository(repository_id, db)
    if repo.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repository_id).first()
    return {
        "repository_id": repo.repository_id,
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


@router.get("/{repository_id}/commits", response_model=CommitsResponse)
def get_repository_commits(repository_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_repository(repository_id, db)
    if repo.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repository_id).first()
    return {"commits_data": github_data.commits_data if github_data else []}


@router.get("/{repository_id}/contributors", response_model=ContributorsResponse)
def get_repository_contributors(repository_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_repository(repository_id, db)
    if repo.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repository_id).first()
    return {"contributors_data": github_data.contributors_data if github_data else []}
