from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Repository, User
from services.auth_service import get_current_user

router = APIRouter()


class RepositorySubmitRequest(BaseModel):
    github_url: str


@router.post("/submit")
def submit_repository(request: RepositorySubmitRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not request.github_url.startswith("https://github.com/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid GitHub URL")

    path_parts = request.github_url.removeprefix("https://github.com/").strip("/").split("/")
    if len(path_parts) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="GitHub URL must contain owner and repo")

    owner_name, repository_name = path_parts[0], path_parts[1]
    repo = Repository(
        user_id=current_user.user_id,
        repository_url=request.github_url,
        repository_name=repository_name,
        owner_name=owner_name,
        language=None,
    )

    db.add(repo)
    db.commit()
    db.refresh(repo)
    return {
        "repository_id": repo.repository_id,
        "repository_url": repo.repository_url,
        "repository_name": repo.repository_name,
        "owner_name": repo.owner_name,
    }


@router.get("/")
def list_repositories(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repos = db.query(Repository).filter(Repository.user_id == current_user.user_id).all()
    return [
        {
            "repository_id": repo.repository_id,
            "repository_url": repo.repository_url,
            "repository_name": repo.repository_name,
            "owner_name": repo.owner_name,
            "language": repo.language,
            "submitted_date": repo.submitted_date,
        }
        for repo in repos
    ]
