"""Schemas for the Student Portal Dashboard, Student Activity, and Activity Comparison."""

from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel

from app.schemas.activity_demo import (
    SIMULATED_DEMO_NOTICE,
    CategoryCountItem,
    GroupActivityBreakdown,
    SimulatedActivityItemOut,
)
from app.schemas.student import StudentProfileOut


class StudentTimetableSlotOut(BaseModel):
    entry_id: int
    day_of_week: str
    start_time: str
    end_time: str
    subject_name: str
    subject_code: Optional[str] = None
    teacher_name: str
    room: Optional[str] = None
    batch: Optional[str] = None
    activity_type: str = "lecture"


class StudentAttendanceSummaryOut(BaseModel):
    total_sessions: int = 0
    present_count: int = 0
    not_sure_count: int = 0
    absent_count: int = 0
    pending_count: int = 0


class StudentNotificationSnippetOut(BaseModel):
    id: int
    notification_type: str
    title: str
    message: str
    is_read: bool
    created_at: datetime


class StudentActivityHighlightsOut(BaseModel):
    is_simulated_demo: bool = True
    notice: str = SIMULATED_DEMO_NOTICE
    total_records: int = 0
    category_counts: Dict[str, int] = {}
    latest_items: List[SimulatedActivityItemOut] = []


class StudentDashboardResponse(BaseModel):
    profile: StudentProfileOut
    today_day: str
    today_date: date
    todays_timetable: List[StudentTimetableSlotOut] = []
    attendance_summary: StudentAttendanceSummaryOut
    recent_notifications: List[StudentNotificationSnippetOut] = []
    activity_highlights: StudentActivityHighlightsOut


class StudentActivityResponse(BaseModel):
    is_simulated_demo: bool = True
    notice: str = SIMULATED_DEMO_NOTICE
    total: int
    demo_count: int
    genuine_count: int
    category_summary: List[CategoryCountItem] = []
    by_date: List[GroupActivityBreakdown] = []
    by_class: List[GroupActivityBreakdown] = []
    items: List[SimulatedActivityItemOut] = []
