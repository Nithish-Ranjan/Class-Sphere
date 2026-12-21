"""Timetable extraction, deterministic validation, recipient detection, publishing, and history schemas."""

from datetime import datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field


ActivityType = Literal["lecture", "lab", "tutorial", "activity", "proctoring", "other"]


class SubjectStaffMappingItem(BaseModel):
    """Subject-to-staff entry read from the timetable's mapping table and matched to faculty DB."""

    subject_code: Optional[str] = Field(default=None, max_length=40)
    subject_name: str = Field(default="", max_length=150)
    staff_name: str = Field(default="", max_length=150)
    matched_teacher_id: Optional[int] = None
    matched_teacher_name: Optional[str] = None
    match_status: Literal[
        "matched_assigned",
        "matched_unassigned",
        "external_or_unlinked",
        "missing",
    ] = "external_or_unlinked"
    confirmed: bool = False


class TimetableEntryInput(BaseModel):
    """Structured timetable slot produced by AI extraction or edited by HOD."""

    sort_order: int = 0
    day_of_week: str = Field(default="", max_length=30)
    period_number: Optional[int] = Field(default=None, ge=1, le=20)
    period_range: Optional[str] = Field(default=None, max_length=30)
    start_time: str = Field(default="", max_length=20)
    end_time: str = Field(default="", max_length=20)
    subject_name: str = Field(default="", max_length=150)
    subject_code: Optional[str] = Field(default=None, max_length=40)
    teacher_name: str = Field(default="", max_length=150)
    teacher_id: Optional[int] = None
    batch: Optional[str] = Field(default=None, max_length=40)
    room: Optional[str] = Field(default=None, max_length=80)
    session_group: Optional[str] = Field(default=None, max_length=80)
    activity_type: ActivityType = "lecture"
    room_confirmed: bool = True
    notes: Optional[str] = Field(default=None, max_length=255)
    confidence_status: Literal["certain", "uncertain", "manual"] = "certain"
    needs_manual_review: bool = False
    review_reason: Optional[str] = Field(default=None, max_length=255)


class TimetableEntryOut(TimetableEntryInput):
    """Persisted or validated timetable slot with matched teacher ID and issue flags."""

    id: Optional[int] = None
    row_issues: List[str] = []


class ValidationIssueOut(BaseModel):
    """Individual conflict, warning, or missing-information finding."""

    code: str
    severity: Literal["critical", "warning", "missing_info"]
    category: str
    message: str
    row_indices: List[int] = []


class VerificationReportOut(BaseModel):
    """Deterministic validation report for a structured timetable."""

    total_entries: int
    successfully_extracted_entries: int
    entries_requiring_review: int
    critical_conflicts: List[ValidationIssueOut]
    warnings: List[ValidationIssueOut]
    missing_information: List[ValidationIssueOut]
    verification_status: Literal["verified", "needs_correction", "blocked"]
    can_publish: bool
    summary: str
    checked_at: datetime


class ExtractionMetadataOut(BaseModel):
    """Metadata returned by the Gemini extraction step."""

    model: str
    detected_title: Optional[str] = None
    detected_department: Optional[str] = None
    detected_class_section: Optional[str] = None
    header_classroom: Optional[str] = None
    batches_detected: List[str] = []
    subject_staff_mappings: List[SubjectStaffMappingItem] = []
    extraction_notes: Optional[str] = None
    unreadable_regions: List[str] = []


class TimetableExtractionResponse(BaseModel):
    """Combined AI extraction + initial deterministic validation response."""

    file_name: str
    mime_type: str
    file_size_bytes: int
    extraction_metadata: ExtractionMetadataOut
    entries: List[TimetableEntryOut]
    verification_report: VerificationReportOut


class ExtractionJobStatusResponse(BaseModel):
    """Status and optional completed payload of an async Gemini extraction job."""

    job_id: str
    status: Literal[
        "pending",
        "preprocessing",
        "extracting",
        "validating",
        "completed",
        "failed",
        "cancelled",
    ]
    status_message: str
    file_name: str
    attempts: int = 0
    model_used: Optional[str] = None
    failure_category: Optional[str] = None
    error_detail: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    result: Optional[TimetableExtractionResponse] = None


class TimetableValidationRequest(BaseModel):
    """Payload to re-validate HOD-edited timetable rows deterministically."""

    academic_year_id: int = Field(..., gt=0)
    semester_id: Optional[int] = Field(default=None, gt=0)
    department_id: int = Field(..., gt=0)
    class_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    entries: List[TimetableEntryInput]
    subject_staff_mappings: List[SubjectStaffMappingItem] = []


class TimetableValidationResponse(BaseModel):
    """Re-validated entries, updated mappings, and verification report."""

    entries: List[TimetableEntryOut]
    subject_staff_mappings: List[SubjectStaffMappingItem] = []
    verification_report: VerificationReportOut


class RecipientTeacherOut(BaseModel):
    teacher_id: int
    teacher_code: str
    full_name: str
    email: str
    designation: str
    subjects: List[str]


class RecipientDetectionResponse(BaseModel):
    academic_year_id: int
    academic_year_label: str
    semester_id: int
    semester_name: str
    department_id: int
    department_name: str
    class_id: int
    class_name: str
    section_id: int
    section_name: str
    recipient_count: int
    recipients: List[RecipientTeacherOut]


class TimetableRecipientRecordOut(BaseModel):
    teacher_id: int
    teacher_code: str
    full_name: str
    email: str
    delivery_status: str
    notified_at: datetime


class TimetableVersionOut(BaseModel):
    id: int
    timetable_id: int
    version_number: int
    file_name: str
    mime_type: str
    file_size_bytes: int
    file_checksum: str
    notes: Optional[str] = None
    publication_status: str
    is_latest: bool
    verification_status: str
    hod_approved: bool
    verified_at: Optional[datetime] = None
    extraction_metadata: Optional[dict[str, Any]] = None
    verification_report: Optional[dict[str, Any]] = None
    published_by_name: str
    published_at: datetime
    file_url: str
    recipient_count: int
    recipients: List[TimetableRecipientRecordOut] = []
    entries: List[TimetableEntryOut] = []


class TimetableSummaryOut(BaseModel):
    id: int
    academic_year_id: int
    academic_year_label: str
    semester_id: int
    semester_name: str
    department_id: int
    department_name: str
    department_code: str
    class_id: int
    class_name: str
    section_id: int
    section_name: str
    status: str
    latest_version_number: int
    latest_published_at: datetime
    latest_file_name: str
    latest_mime_type: str
    latest_file_url: str
    latest_verification_status: str
    latest_recipient_count: int
    versions: List[TimetableVersionOut] = []


class TimetablePublishResponse(BaseModel):
    message: str
    timetable: TimetableSummaryOut
    published_version: TimetableVersionOut
    recipient_count: int
