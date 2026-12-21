"""Schemas for two-photo attendance sessions, verification telemetry, and manual corrections."""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class StartAttendanceRequest(BaseModel):
    """Faculty request to open an attendance session tied to an HOD timetable entry or assignment."""

    timetable_entry_id: Optional[int] = Field(default=None, gt=0)
    assignment_id: Optional[int] = Field(default=None, gt=0)
    session_date: Optional[date] = None


class ManualReviewRequest(BaseModel):
    """Faculty manual attendance override/review decision with mandatory audit reason."""

    final_status: Literal["present", "absent"]
    correction_reason: str = Field(..., min_length=3, max_length=500)


class AttendanceRecordOut(BaseModel):
    """Per-student attendance record (strictly omits raw face embeddings and disk paths)."""

    id: int
    session_id: int
    student_id: Optional[int] = None
    student_code: str
    student_name: str
    batch: Optional[str] = None
    manual_attendance_only: bool
    face_enrollment_status: str
    subject_name: str
    submitted_at: Optional[datetime] = None
    selfie_verification_status: str
    selfie_similarity: Optional[float] = None
    classroom_verification_status: str
    classroom_similarity_ref: Optional[float] = None
    classroom_similarity_selfie: Optional[float] = None
    calibrated_confidence_pct: Optional[float] = None
    classroom_face_index: Optional[int] = None
    final_status: str
    manual_review_required: bool
    decision_notes: Optional[str] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    correction_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AttendanceSessionOut(BaseModel):
    """Summary & classroom verification metadata for a faculty attendance session."""

    id: int
    faculty_id: int
    faculty_name: str
    academic_year_id: int
    academic_year_label: str
    semester_id: int
    semester_name: str
    class_id: int
    class_name: str
    class_code: str
    section_id: int
    section_name: str
    timetable_entry_id: Optional[int] = None
    subject_name: str
    subject_code: Optional[str] = None
    batch: Optional[str] = None
    session_date: date
    status: str
    classroom_photo_uploaded: bool
    classroom_photo_uploaded_at: Optional[datetime] = None
    classroom_faces_detected: int
    classroom_usable_faces: int
    unidentified_faces_count: int = 0
    classroom_image_width: Optional[int] = None
    classroom_image_height: Optional[int] = None
    classroom_processing_ms: Optional[int] = None
    classroom_extraction_notes: Optional[str] = None
    started_at: datetime
    closed_at: Optional[datetime] = None
    total_students: int
    submitted_count: int
    present_count: int
    not_sure_count: int
    absent_count: int
    pending_count: int


class DetectedFaceOverlayOut(BaseModel):
    """Visual face bounding-box metadata for the faculty classroom viewer (strictly no embeddings)."""

    face_index: int
    bbox_xyxy: List[float]
    status: Literal["verified", "uncertain", "unidentified"]
    label: str
    matched_student_id: Optional[int] = None
    matched_student_code: Optional[str] = None
    matched_student_name: Optional[str] = None
    matched_batch: Optional[str] = None
    attendance_record_id: Optional[int] = None
    calibrated_confidence_pct: Optional[float] = None
    quality_note: Optional[str] = None


class AttendanceSessionDetailOut(AttendanceSessionOut):
    """Session summary plus full per-student roster and visual face-detection overlays."""

    records: List[AttendanceRecordOut] = []
    detected_faces: List[DetectedFaceOverlayOut] = []


class ClassroomUploadResponse(BaseModel):
    session: AttendanceSessionDetailOut
    message: str


class StudentAttendanceSessionOut(BaseModel):
    """Student-facing active/past session item showing ONLY that student's own outcome."""

    session_id: int
    subject_name: str
    subject_code: Optional[str] = None
    faculty_name: str
    class_name: str
    section_name: str
    batch: Optional[str] = None
    session_date: date
    status: str
    started_at: datetime
    closed_at: Optional[datetime] = None
    classroom_photo_uploaded: bool
    my_record: Optional[AttendanceRecordOut] = None


class StudentSelfieResponse(BaseModel):
    message: str
    record: AttendanceRecordOut
