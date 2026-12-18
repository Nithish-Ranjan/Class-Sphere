"""HOD dashboard overview schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class ActivityItemOut(BaseModel):
    id: int
    action: str
    entity_type: str
    entity_id: Optional[int] = None
    summary: str
    actor_name: Optional[str] = None
    created_at: datetime


class TimetableStatusOverview(BaseModel):
    published_timetables: int
    total_class_sections: int
    total_versions_published: int
    latest_published_at: Optional[datetime] = None
    status_label: str


class DashboardOverviewResponse(BaseModel):
    hod_name: str
    department_name: str
    department_code: str
    current_academic_year: str
    current_semester: str
    total_teachers: int
    total_classes: int
    total_sections: int
    timetable_status: TimetableStatusOverview
    recent_activity: List[ActivityItemOut]
