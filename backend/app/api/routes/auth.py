"""Authentication, session, and HOD settings routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context
from app.core.database import get_db
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    SettingsUpdateRequest,
    UserProfileResponse,
)
from app.services.activity_service import record_activity
from app.services.auth_service import authenticate_user, revoke_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        department_code=user.department.code if user.department else None,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    """Authenticate an active Class Sphere user (HOD, Faculty, or Student) and return a JWT."""
    token, expires_at, user = authenticate_user(
        db,
        payload.email,
        payload.password,
        portal=payload.portal,
    )
    return LoginResponse(
        access_token=token,
        expires_at=expires_at,
        user=_to_profile(user),
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Invalidate the caller's current JWT token."""
    revoke_token(db, auth.jti, auth.user.id, auth.exp, auth.user.full_name, auth.user.role.value)
    return LogoutResponse(message="Successfully signed out.")


@router.get("/me", response_model=UserProfileResponse)
def get_me(auth: AuthContext = Depends(get_auth_context)) -> UserProfileResponse:
    """Return the currently authenticated user's profile."""
    return _to_profile(auth.user)


@router.patch("/settings", response_model=UserProfileResponse)
def update_settings(
    payload: SettingsUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update display name or password for the authenticated user."""
    user = auth.user

    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Full name must be at least 2 characters.",
            )
        user.full_name = cleaned_name

    if payload.new_password is not None:
        if not payload.current_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is required to set a new password.",
            )
        if not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        user.password_hash = hash_password(payload.new_password)

    record_activity(
        db,
        actor_id=user.id,
        action="hod_settings_updated",
        entity_type="user",
        entity_id=user.id,
        summary=f"{user.full_name} updated account settings.",
    )
    db.commit()
    db.refresh(user)
    return _to_profile(user)
