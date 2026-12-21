"""Faculty and assignment schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class TeacherAssignmentInput(BaseModel):
    """Input payload for assigning a subject/class/section to a faculty member."""

    academic_year_id: int = Field(..., gt=0)
    semester_id: Optional[int] = Field(default=None, gt=0)
    class_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    subject_name: str = Field(..., min_length=1, max_length=150)
    subject_code: Optional[str] = Field(default=None, max_length=30)


class TeacherAssignmentOut(BaseModel):
    id: int
    academic_year_id: int
    academic_year_label: str
    semester_id: int
    semester_name: str
    class_id: int
    class_name: str
    class_code: str
    section_id: int
    section_name: str
    subject_name: str
    subject_code: Optional[str] = None


class TeacherOut(BaseModel):
    id: int
    teacher_code: str
    full_name: str
    email: str
    phone_number: Optional[str] = None
    department_id: int
    department_name: str
    department_code: str
    designation: str
    specialization: Optional[str] = None
    is_active: bool
    has_portal_account: bool = False
    created_at: Optional[datetime] = None
    attendance_sessions_count: int = 0
    assignments: List[TeacherAssignmentOut] = []


class FacultyCreateRequest(BaseModel):
    """HOD payload to create a new faculty profile, teacher login account, and optional assignments."""

    full_name: str = Field(..., min_length=2, max_length=150)
    teacher_code: str = Field(..., min_length=2, max_length=50)
    email: EmailStr
    phone_number: Optional[str] = Field(default=None, max_length=30)
    department_id: int = Field(..., gt=0)
    designation: str = Field(default="Assistant Professor", min_length=2, max_length=100)
    specialization: Optional[str] = Field(default=None, max_length=150)
    password: str = Field(..., min_length=8, max_length=256)
    is_active: bool = True
    assignments: List[TeacherAssignmentInput] = Field(default_factory=list)


class FacultyUpdateRequest(BaseModel):
    """HOD payload to update an existing faculty member's profile details."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    teacher_code: Optional[str] = Field(default=None, min_length=2, max_length=50)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(default=None, max_length=30)
    department_id: Optional[int] = Field(default=None, gt=0)
    designation: Optional[str] = Field(default=None, min_length=2, max_length=100)
    specialization: Optional[str] = Field(default=None, max_length=150)


class FacultyAssignmentsUpdateRequest(BaseModel):
    """HOD payload to replace or update a faculty member's class/section/subject assignments."""

    assignments: List[TeacherAssignmentInput] = Field(default_factory=list)


class FacultyStatusUpdateRequest(BaseModel):
    """HOD payload to activate or deactivate a faculty profile and linked login account."""

    is_active: bool


class EnableFacultyLoginRequest(BaseModel):
    password: str = Field(..., min_length=8, max_length=256)


class EnableFacultyLoginResponse(BaseModel):
    teacher_id: int
    user_id: int
    email: str
    full_name: str
    message: str


class FacultyListResponse(BaseModel):
    items: List[TeacherOut]
    total: int
