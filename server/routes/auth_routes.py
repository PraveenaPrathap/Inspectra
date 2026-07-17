from fastapi import APIRouter, Depends, HTTPException, status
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

    class Config:
        schema_extra = {
            "example": {
                "name": "Alice Example",
                "email": "alice@example.com",
                "password": "SuperSecret123"
            }
        }


class RegisterResponse(BaseModel):
    user_id: int
    name: str
    email: EmailStr
    role: str

    class Config:
        schema_extra = {
            "example": {
                "user_id": 1,
                "name": "Alice Example",
                "email": "alice@example.com",
                "role": "developer"
            }
        }


class LoginResponse(BaseModel):
    access_token: str
    token_type: str

    class Config:
        schema_extra = {
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer"
            }
        }


class UserResponse(BaseModel):
    user_id: int
    name: str
    email: EmailStr
    role: str

    class Config:
        schema_extra = {
            "example": {
                "user_id": 1,
                "name": "Alice Example",
                "email": "alice@example.com",
                "role": "developer"
            }
        }


class LoginRequest(BaseModel):
    email: EmailStr
    password: str

    class Config:
        schema_extra = {
            "example": {
                "email": "test@gmail.com",
                "password": "test@123"
            }
        }


@router.post("/register", response_model=RegisterResponse)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    if get_user_by_email(db, request.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    user = create_user(db, name=request.name, email=request.email, password=request.password)
    return {"user_id": user.user_id, "name": user.name, "email": user.email, "role": user.role}


@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = get_user_by_email(db, email=request.email)
    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return {"user_id": current_user.user_id, "name": current_user.name, "email": current_user.email, "role": current_user.role}
