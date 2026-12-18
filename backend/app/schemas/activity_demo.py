"""Schemas for DEMO ONLY simulated student activity and comparison views."""

from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel

ActivityCategoryLiteral = Literal[
    "Phone usage",
    "Talking",
    "Attentive",
    "Other classroom activity",
]

SIMULATED_DEMO_NOTICE = (
    "DEMO DATA — SIMULATED: For academic demonstration only. "
    "Actual CCTV-based student monitoring is future scope and is NOT active."
)


class SimulatedActivityItemOut(BaseModel):
    id: int
    student_id: int
    student_code: str
    student_name: str
    class_id: int
    class_name: str
    class_code: str
    section_id: int
    section_name: str
    subject_name: str
    session_label: str
    activity_category: str
    activity_summary: str
    duration_minutes: Optional[int] = None
    event_count: int = 1
    recorded_at: datetime
    is_simulated: bool = True
    data_source: str = "DEMO DATA — SIMULATED"


class SimulatedActivityListResponse(BaseModel):
    is_simulated_demo: bool = True
    notice: str = SIMULATED_DEMO_NOTICE
    items: List[SimulatedActivityItemOut]
    total: int


class SimulatedGenerateResponse(BaseModel):
    created_count: int
    message: str
    is_simulated_demo: bool = True


class CategoryCountItem(BaseModel):
    category: str
    count: int
    percentage: Optional[float] = None


class GroupActivityBreakdown(BaseModel):
    group_key: str
    label: str
    sublabel: Optional[str] = None
    total_events: int
    category_counts: Dict[str, int]
    attentive_share_pct: Optional[float] = None


class ActivityComparisonResponse(BaseModel):
    is_simulated_demo: bool = True
    notice: str = SIMULATED_DEMO_NOTICE
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    total_records: int
    insufficient_data_for_percentages: bool
    category_distribution: List[CategoryCountItem]
    by_student: List[GroupActivityBreakdown]
    by_class_section: List[GroupActivityBreakdown]
    by_session: List[GroupActivityBreakdown]
    by_date: List[GroupActivityBreakdown] = []
