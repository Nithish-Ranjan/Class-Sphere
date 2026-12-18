"""Authentication and user session schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """Credentials payload for user sign-in."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    portal: Optional[Literal["hod", "teacher", "student"]] = None


class UserProfileResponse(BaseModel):
    """Public profile returned for the authenticated user."""

    id: int
    email: EmailStr
    full_name: str
    role: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    is_active: bool
    created_at: datetime


class LoginResponse(BaseModel):
    """JWT access token and authenticated user metadata."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserProfileResponse


class LogoutResponse(BaseModel):
    """Confirmation of token revocation."""

    message: str


class SettingsUpdateRequest(BaseModel):
    """Allowed HOD profile / display settings update."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    current_password: Optional[str] = Field(default=None, min_length=1, max_length=256)
    new_password: Optional[str] = Field(default=None, min_length=8, max_length=256)
