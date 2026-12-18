"""FastAPI dependencies for authentication and role enforcement (HOD, Teacher, Student)."""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.faculty import TeacherProfile
from app.models.student import StudentProfile
from app.models.user import User, UserRole
from app.services.auth_service import is_token_revoked

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    """Authenticated user paired with decoded JWT metadata."""

    user: User
    jti: str
    exp: int


def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Validate Bearer JWT, check revocation status, and load active user."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired or is invalid. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    jti = str(payload["jti"])
    if is_token_revoked(db, jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This session has been logged out. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token subject.",
        ) from exc

    user = (
        db.query(User)
        .options(joinedload(User.department))
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )

    return AuthContext(user=user, jti=jti, exp=int(payload["exp"]))


def require_hod(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
    """Ensure the authenticated user holds the HOD role."""
    if auth.user.role != UserRole.HOD:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Head of Department (HOD) privileges are required for this action.",
        )
    return auth


def require_teacher(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> tuple[AuthContext, TeacherProfile]:
    """Ensure the authenticated user holds the Teacher role and has an active TeacherProfile."""
    if auth.user.role != UserRole.TEACHER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faculty (Teacher) privileges are required for this action.",
        )
    teacher = (
        db.query(TeacherProfile)
        .options(joinedload(TeacherProfile.department))
        .filter(TeacherProfile.user_id == auth.user.id, TeacherProfile.is_active.is_(True))
        .first()
    )
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active faculty profile is linked to this account. Contact your HOD.",
        )
    return auth, teacher


def require_student(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> tuple[AuthContext, StudentProfile]:
    """Ensure the authenticated user holds the Student role and has an active StudentProfile."""
    if auth.user.role != UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student privileges are required for this action.",
        )
    student = (
        db.query(StudentProfile)
        .options(
            joinedload(StudentProfile.department),
            joinedload(StudentProfile.academic_year),
            joinedload(StudentProfile.academic_class),
            joinedload(StudentProfile.section),
            joinedload(StudentProfile.user),
        )
        .filter(StudentProfile.user_id == auth.user.id, StudentProfile.is_active.is_(True))
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active student profile is linked to this account. Contact your HOD.",
        )
    return auth, student
