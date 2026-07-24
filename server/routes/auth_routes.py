from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from services.auth_service import (
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    create_user,
    get_user_by_email,
    get_current_user,
    verify_password,
)

router = APIRouter()


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str


@router.post("/register")
def register(form_data: RegisterRequest, db: Session = Depends(get_db)):
    if get_user_by_email(db, form_data.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = create_user(db, name=form_data.name, email=form_data.email, password=form_data.password)
    return {"user_id": user.user_id, "name": user.name, "email": user.email, "role": user.role}


@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = get_user_by_email(db, email=form_data.username)
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {"user_id": current_user.user_id, "name": current_user.name, "email": current_user.email, "role": current_user.role}
