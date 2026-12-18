"""Authentication and session management service."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.models.user import RevokedToken, User, UserRole
from app.services.activity_service import record_activity


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    portal: str | None = None,
) -> tuple[str, datetime, User]:
    """Authenticate an active HOD, Faculty, or Student user with Argon2id verification and issue a JWT."""
    normalized_email = email.strip().lower()
    user = (
        db.execute(
            select(User)
            .options(joinedload(User.department))
            .where(User.email == normalized_email)
        )
        .scalar_one_or_none()
    )

    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please check your credentials and try again.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is currently inactive. Contact the system administrator.",
        )

    if user.role not in (UserRole.HOD, UserRole.TEACHER, UserRole.STUDENT):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Unsupported account role.",
        )

    if portal and user.role.value != portal:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied. This portal is restricted to {portal.upper()} accounts.",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    token, _jti, expires_at = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        extra_claims={"email": user.email},
    )

    record_activity(
        db,
        actor_id=user.id,
        action=f"{user.role.value}_login",
        entity_type="user",
        entity_id=user.id,
        summary=f"{user.full_name} signed in ({user.role.value}).",
    )
    db.commit()
    db.refresh(user)
    return token, expires_at, user


def revoke_token(
    db: Session,
    jti: str,
    user_id: int,
    exp_timestamp: int,
    full_name: str,
    role_value: str = "hod",
) -> None:
    """Revoke a JWT token so it can no longer be used for protected endpoints."""
    existing = db.execute(select(RevokedToken).where(RevokedToken.jti == jti)).scalar_one_or_none()
    if not existing:
        expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        db.add(RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at))
        record_activity(
            db,
            actor_id=user_id,
            action=f"{role_value}_logout",
            entity_type="user",
            entity_id=user_id,
            summary=f"{full_name} signed out ({role_value}).",
        )
        db.commit()


def is_token_revoked(db: Session, jti: str) -> bool:
    """Check whether a token ID has been explicitly revoked."""
    row = db.execute(select(RevokedToken.id).where(RevokedToken.jti == jti)).scalar_one_or_none()
    return row is not None
