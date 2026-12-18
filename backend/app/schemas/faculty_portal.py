"""Schemas for the Faculty Dashboard, HOD-linked Timetable, and Assignments."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class FacultyTimetableSlotOut(BaseModel):
    """Single published timetable slot belonging strictly to the signed-in faculty member."""

    entry_id: int
    timetable_id: int
    timetable_version_id: int
    academic_year_id: int
    academic_year_label: str
    semester_id: int
    semester_name: str
    class_id: int
    class_name: str
    class_code: str
    section_id: int
    section_name: str
    day_of_week: str
    period_number: Optional[int] = None
    period_range: Optional[str] = None
    start_time: str
    end_time: str
    subject_name: str
    subject_code: Optional[str] = None
    batch: Optional[str] = None
    room: Optional[str] = None
    activity_type: str = "lecture"
    is_today: bool = False


class FacultyAssignmentSummaryOut(BaseModel):
    """HOD-configured subject and class/section assignment with enrolled student count."""

    assignment_id: int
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
    student_count: int = 0


class FacultyTimetableResponse(BaseModel):
    teacher_id: int
    teacher_name: str
    teacher_code: str
    department_name: str
    slots: List[FacultyTimetableSlotOut]
    assignments: List[FacultyAssignmentSummaryOut]
    configuration_message: Optional[str] = None


class FacultyAttendanceSummaryOut(BaseModel):
    sessions_today: int = 0
    open_sessions: int = 0
    closed_sessions: int = 0
    present_count: int = 0
    not_sure_count: int = 0
    absent_count: int = 0


class FacultyPendingSessionOut(BaseModel):
    session_id: int
    subject_name: str
    class_name: str
    section_name: str
    status: str
    not_sure_count: int = 0


class FacultyDashboardResponse(BaseModel):
    teacher_id: int
    teacher_name: str
    teacher_code: str
    designation: str
    department_name: str
    department_code: str
    today_day: str
    today_date: date
    todays_classes: List[FacultyTimetableSlotOut]
    next_scheduled_class: Optional[FacultyTimetableSlotOut] = None
    todays_attendance_summary: FacultyAttendanceSummaryOut
    pending_attendance_sessions: List[FacultyPendingSessionOut]
    important_notifications_count: int = 0
    unresolved_sos_count: int = 0
    assigned_subjects_count: int = 0
    configuration_message: Optional[str] = None


class FacultyProfileOut(BaseModel):
    teacher_id: int
    user_id: int
    teacher_code: str
    full_name: str
    email: str
    phone_number: Optional[str] = None
    department_id: int
    department_name: str
    department_code: str
    designation: str
    specialization: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    assignments: List[FacultyAssignmentSummaryOut] = []


class FacultyProfileUpdateRequest(BaseModel):
    """Permitted faculty self-service profile updates (excludes role, dept, or HOD assignments)."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    specialization: Optional[str] = Field(default=None, max_length=150)
    current_password: Optional[str] = Field(default=None, min_length=1, max_length=256)
    new_password: Optional[str] = Field(default=None, min_length=8, max_length=256)
