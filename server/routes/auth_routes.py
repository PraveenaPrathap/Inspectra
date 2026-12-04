from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User, UserSession
from app.schemas import (
    PasswordChangeRequest,
    ProfileUpdateRequest,
    HRRequest,
    RefreshRequest,
    RegisterRequest,
    SessionResponse,
    TokenResponse,
    UserResponse,
)
from services.auth_service import (
    AuthContext,
    add_audit_event,
    create_session,
    create_user,
    get_current_auth,
    get_current_user,
    get_password_hash,
    get_user_by_email,
    perform_dummy_password_check,
    revoke_all_sessions,
    revoke_other_sessions,
    revoke_session,
    rotate_refresh_token,
    utc_now,
    verify_and_upgrade_password,
    verify_password,
)


router = APIRouter()
users_router = APIRouter()
settings = get_settings()


def request_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def request_id(request: Request) -> str | None:
    return request.headers.get("X-Request-ID")


def user_response(user: User) -> UserResponse:
    return UserResponse(
        user_id=user.public_id,
        name=user.name,
        email=user.email,
        role=user.role,
        status=user.status,
        github_username=user.github_username,
        github_identity_status=user.github_identity_status,
        created_at=user.created_at,
    )


def token_response(user: User, access_token: str) -> TokenResponse:
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=user_response(user),
    )


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path="/api/v1/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path="/api/v1/auth",
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    form_data: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    if get_user_by_email(db, form_data.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    try:
        user = create_user(
            db,
            name=form_data.name,
            email=form_data.email,
            password=form_data.password,
            role="developer",
        )
        _, refresh_token, access_token = create_session(
            db,
            user,
            ip_address=request_ip(request),
            user_agent=request.headers.get("User-Agent"),
        )
        add_audit_event(
            db,
            action="user.register",
            outcome="success",
            actor_user=user,
            resource_id=str(user.public_id),
            metadata={"role": "developer"},
            request_id=request_id(request),
            ip_address=request_ip(request),
        )
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from exc

    set_refresh_cookie(response, refresh_token)
    return token_response(user, access_token)


@router.post("/hr-request", status_code=status.HTTP_201_CREATED)
def request_hr_access(
    form_data: HRRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Create a pending HR account. An administrator must activate it."""
    if get_user_by_email(db, form_data.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    try:
        user = create_user(
            db,
            name=form_data.name,
            email=form_data.email,
            password=form_data.password,
            role="reviewer",
            user_status="pending",
        )
        add_audit_event(
            db,
            action="hr.access_request",
            outcome="success",
            actor_user=user,
            resource_id=str(user.public_id),
            metadata={"role": "reviewer", "status": "pending"},
            request_id=request_id(request),
            ip_address=request_ip(request),
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from exc
    return {"message": "Your HR access request was sent to an administrator for approval."}


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = get_user_by_email(db, email=form_data.username)
    if user is None:
        perform_dummy_password_check(form_data.password)
    valid = bool(
        user
        and verify_and_upgrade_password(db, user, form_data.password)
    )
    if not valid or user is None or user.status != "active":
        add_audit_event(
            db,
            action="auth.login",
            outcome="failure",
            actor_user=user,
            resource_id=str(user.public_id) if user else None,
            metadata={"reason": "invalid_credentials_or_inactive"},
            request_id=request_id(request),
            ip_address=request_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    _, refresh_token, access_token = create_session(
        db,
        user,
        ip_address=request_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    user.last_login_at = utc_now()
    add_audit_event(
        db,
        action="auth.login",
        outcome="success",
        actor_user=user,
        resource_id=str(user.public_id),
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    set_refresh_cookie(response, refresh_token)
    return token_response(user, access_token)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(
        default=None,
        alias=settings.refresh_cookie_name,
    ),
    db: Session = Depends(get_db),
):
    raw_token = body.refresh_token if body and body.refresh_token else cookie_token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required",
        )

    user, _, new_refresh_token, access_token = rotate_refresh_token(
        db,
        raw_token,
    )
    add_audit_event(
        db,
        action="auth.refresh",
        outcome="success",
        actor_user=user,
        resource_id=str(user.public_id),
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    set_refresh_cookie(response, new_refresh_token)
    return token_response(user, access_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    revoke_session(auth.session, "user_logout")
    add_audit_event(
        db,
        action="auth.logout",
        outcome="success",
        actor_user=auth.user,
        resource_type="session",
        resource_id=str(auth.session.id),
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    count = revoke_all_sessions(db, auth.user, "user_logout_all")
    add_audit_event(
        db,
        action="auth.logout_all",
        outcome="success",
        actor_user=auth.user,
        resource_id=str(auth.user.public_id),
        metadata={"revoked_session_count": count},
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@users_router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return user_response(current_user)


@users_router.patch("/me", response_model=UserResponse)
def update_profile(
    form_data: ProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    changes = form_data.model_dump(exclude_unset=True)
    if "name" in changes:
        current_user.name = changes["name"].strip()
    if "github_username" in changes:
        current_user.github_username = changes["github_username"]
        current_user.github_identity_status = (
            "self_declared_unverified"
            if changes["github_username"]
            else "not_provided"
        )

    add_audit_event(
        db,
        action="user.profile_update",
        outcome="success",
        actor_user=current_user,
        resource_id=str(current_user.public_id),
        metadata={"changed_fields": sorted(changes)},
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    db.refresh(current_user)
    return user_response(current_user)


@users_router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    form_data: PasswordChangeRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    if not verify_password(
        form_data.current_password,
        auth.user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    auth.user.password_hash = get_password_hash(form_data.new_password)
    auth.user.password_changed_at = datetime.now(timezone.utc)
    revoked_count = revoke_other_sessions(
        db,
        auth.user,
        auth.session.id,
        "password_changed",
    )
    add_audit_event(
        db,
        action="user.password_change",
        outcome="success",
        actor_user=auth.user,
        resource_id=str(auth.user.public_id),
        metadata={"revoked_other_sessions": revoked_count},
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@users_router.get("/me/sessions", response_model=list[SessionResponse])
def list_sessions(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == auth.user.user_id)
        .order_by(UserSession.created_at.desc())
        .all()
    )
    return [
        SessionResponse(
            session_id=session.id,
            created_at=session.created_at,
            expires_at=session.expires_at,
            last_used_at=session.last_used_at,
            revoked_at=session.revoked_at,
            user_agent=session.user_agent,
            ip_address=session.ip_address,
            current=session.id == auth.session.id,
        )
        for session in sessions
    ]


@users_router.delete(
    "/me/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_session(
    session_id: UUID,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    session = (
        db.query(UserSession)
        .filter(
            UserSession.id == session_id,
            UserSession.user_id == auth.user.user_id,
        )
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    revoke_session(session, "user_session_revoked")
    add_audit_event(
        db,
        action="auth.session_revoke",
        outcome="success",
        actor_user=auth.user,
        resource_type="session",
        resource_id=str(session.id),
        request_id=request_id(request),
        ip_address=request_ip(request),
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
