"""Schemas for student creation, privacy consent, and face reference enrollment."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class StudentCreateRequest(BaseModel):
    """HOD/admin payload to register a student linked to an existing class & section."""

    student_code: str = Field(..., min_length=2, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=256)
    academic_year_id: int = Field(..., gt=0)
    department_id: int = Field(..., gt=0)
    class_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    batch: Optional[str] = Field(default=None, max_length=40)
    manual_attendance_only: bool = False


class StudentBulkImportRequest(BaseModel):
    """Batch import of student accounts within an existing class & section."""

    students: List[StudentCreateRequest] = Field(..., min_length=1, max_length=200)


class StudentProfileOut(BaseModel):
    """Public student metadata (strictly omits raw face embeddings and internal storage paths)."""

    id: int
    user_id: int
    student_code: str
    full_name: str
    email: str
    department_id: int
    department_name: str
    department_code: str
    academic_year_id: int
    academic_year_label: str
    class_id: Optional[int] = None
    class_name: Optional[str] = None
    class_code: Optional[str] = None
    section_id: Optional[int] = None
    section_name: Optional[str] = None
    batch: Optional[str] = None
    biometric_consent: bool
    consent_granted_at: Optional[datetime] = None
    consent_withdrawn_at: Optional[datetime] = None
    manual_attendance_only: bool
    face_enrollment_status: str
    face_enrolled_at: Optional[datetime] = None
    preprocessing_version: Optional[str] = None
    is_active: bool
    attendance_records_count: int = 0
    created_at: datetime


class StudentReassignRequest(BaseModel):
    """HOD payload to assign or move an existing student to a class, section, and optional batch."""

    academic_year_id: Optional[int] = Field(default=None, gt=0)
    class_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    batch: Optional[str] = Field(default=None, max_length=40)


class StudentUpdateRequest(BaseModel):
    """HOD payload to edit a student's profile details without altering enrollment or history."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    student_code: Optional[str] = Field(default=None, min_length=2, max_length=50)
    email: Optional[str] = Field(default=None, min_length=5, max_length=255)
    batch: Optional[str] = Field(default=None, max_length=40)
    manual_attendance_only: Optional[bool] = None


class StudentStatusUpdateRequest(BaseModel):
    """HOD payload to activate or deactivate a student account without deleting historical records."""

    is_active: bool


class StudentManagementActionResponse(BaseModel):
    message: str
    student: StudentProfileOut


class StudentDeleteResponse(BaseModel):
    deleted_student_id: int
    message: str
    anonymized_attendance_records: int = 0


class StudentListResponse(BaseModel):
    items: List[StudentProfileOut]
    total: int


class StudentConsentRequest(BaseModel):
    """Student decision on biometric face enrollment consent or manual attendance alternative."""

    consent_given: bool
    manual_attendance_only: Optional[bool] = None


class FaceQualityMetricsOut(BaseModel):
    """Non-biometric quality telemetry returned after enrollment/selfie inspection."""

    confidence: float
    box_width: float
    box_height: float
    blur_laplacian: float
    brightness_mean: float
    clipped_ratio: float


class FaceEnrollmentResponse(BaseModel):
    student: StudentProfileOut
    detected_face_count: int
    quality_metrics: FaceQualityMetricsOut
    message: str
