from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AuditEvent, User, UserSession


settings = get_settings()
pwd_context = CryptContext(
    schemes=["argon2", "pbkdf2_sha256"],
    deprecated=["pbkdf2_sha256"],
)
DUMMY_PASSWORD_HASH = pwd_context.hash("inspectra-dummy-password-value")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (TypeError, ValueError):
        return False


def verify_and_upgrade_password(
    db: Session,
    user: User,
    plain_password: str,
) -> bool:
    try:
        valid, upgraded_hash = pwd_context.verify_and_update(
            plain_password,
            user.password_hash,
        )
    except (TypeError, ValueError):
        return False

    if valid and upgraded_hash:
        user.password_hash = upgraded_hash
        db.flush()
    return valid


def perform_dummy_password_check(plain_password: str) -> None:
    """Reduce account-existence timing differences during failed login."""
    verify_password(plain_password, DUMMY_PASSWORD_HASH)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    normalized = normalize_email(email)
    return (
        db.query(User)
        .filter(func.lower(User.email) == normalized)
        .first()
    )


def get_user_by_public_id(db: Session, public_id: UUID) -> User | None:
    return db.query(User).filter(User.public_id == public_id).first()


def create_user(
    db: Session,
    name: str,
    email: str,
    password: str,
    role: str = "developer",
    user_status: str = "active",
) -> User:
    user = User(
        name=name.strip(),
        email=normalize_email(email),
        password_hash=get_password_hash(password),
        role=role,
        status=user_status,
    )
    db.add(user)
    db.flush()
    return user


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user: User, session: UserSession) -> str:
    now = utc_now()
    expires_at = now + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": str(user.public_id),
        "role": user.role,
        "session_id": str(session.id),
        "type": "access",
        "iat": now,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def create_session(
    db: Session,
    user: User,
    *,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[UserSession, str, str]:
    refresh_token = secrets.token_urlsafe(48)
    session = UserSession(
        user_id=user.user_id,
        refresh_token_hash=hash_refresh_token(refresh_token),
        expires_at=utc_now()
        + timedelta(days=settings.refresh_token_expire_days),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(session)
    db.flush()
    access_token = create_access_token(user, session)
    return session, refresh_token, access_token


def rotate_refresh_token(
    db: Session,
    raw_refresh_token: str,
) -> tuple[User, UserSession, str, str]:
    token_hash = hash_refresh_token(raw_refresh_token)
    session = (
        db.query(UserSession)
        .filter(UserSession.refresh_token_hash == token_hash)
        .first()
    )
    now = utc_now()
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
    ):
        raise INVALID_CREDENTIALS

    user = db.query(User).filter(User.user_id == session.user_id).first()
    if user is None or user.status != "active":
        raise INVALID_CREDENTIALS

    new_refresh_token = secrets.token_urlsafe(48)
    session.refresh_token_hash = hash_refresh_token(new_refresh_token)
    session.last_used_at = now
    db.flush()
    access_token = create_access_token(user, session)
    return user, session, new_refresh_token, access_token


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
        )
        if payload.get("type") != "access":
            raise JWTError("Invalid token type")
        UUID(payload["sub"])
        UUID(payload["session_id"])
        return payload
    except (JWTError, KeyError, TypeError, ValueError) as exc:
        raise INVALID_CREDENTIALS from exc


def get_current_auth(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    payload = decode_access_token(token)
    user_public_id = UUID(payload["sub"])
    session_id = UUID(payload["session_id"])

    user = get_user_by_public_id(db, user_public_id)
    session = (
        db.query(UserSession)
        .filter(UserSession.id == session_id)
        .first()
    )
    if (
        user is None
        or user.status != "active"
        or session is None
        or session.user_id != user.user_id
        or session.revoked_at is not None
        or session.expires_at <= utc_now()
    ):
        raise INVALID_CREDENTIALS
    return AuthContext(user=user, session=session)


def get_current_user(
    auth: AuthContext = Depends(get_current_auth),
) -> User:
    return auth.user


def revoke_session(session: UserSession, reason: str) -> None:
    if session.revoked_at is None:
        session.revoked_at = utc_now()
        session.revoke_reason = reason


def revoke_other_sessions(
    db: Session,
    user: User,
    current_session_id: UUID,
    reason: str,
) -> int:
    sessions = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user.user_id,
            UserSession.id != current_session_id,
            UserSession.revoked_at.is_(None),
        )
        .all()
    )
    for session in sessions:
        revoke_session(session, reason)
    return len(sessions)


def revoke_all_sessions(
    db: Session,
    user: User,
    reason: str,
) -> int:
    sessions = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user.user_id,
            UserSession.revoked_at.is_(None),
        )
        .all()
    )
    for session in sessions:
        revoke_session(session, reason)
    return len(sessions)


def add_audit_event(
    db: Session,
    *,
    action: str,
    outcome: str,
    actor_user: User | None = None,
    resource_type: str = "user",
    resource_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=actor_user.user_id if actor_user else None,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        event_metadata=metadata or {},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.add(event)
    return event
