"""Schemas for the Faculty Class Log combining HOD timetable, attendance records, and faculty notes."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ClassLogNoteOut(BaseModel):
    id: int
    attendance_session_id: Optional[int] = None
    timetable_entry_id: Optional[int] = None
    class_id: int
    section_id: int
    subject_name: str
    log_date: date
    note_text: str
    created_by_name: str
    updated_by_name: str
    created_at: datetime
    updated_at: datetime


class ClassLogNoteCreateRequest(BaseModel):
    attendance_session_id: Optional[int] = Field(default=None, gt=0)
    assignment_id: Optional[int] = Field(default=None, gt=0)
    timetable_entry_id: Optional[int] = Field(default=None, gt=0)
    log_date: Optional[date] = None
    note_text: str = Field(..., min_length=2, max_length=2000)


class ClassLogNoteUpdateRequest(BaseModel):
    note_text: str = Field(..., min_length=2, max_length=2000)


class ClassLogEntryOut(BaseModel):
    """Unified Class Log entry representing an actual attendance session or standalone log note."""

    log_key: str
    log_date: date
    subject_name: str
    subject_code: Optional[str] = None
    class_id: int
    class_name: str
    class_code: str
    section_id: int
    section_name: str
    batch: Optional[str] = None
    faculty_name: str
    scheduled_info: Optional[str] = None
    attendance_session_id: Optional[int] = None
    session_status: str  # "completed" | "pending_review" | "open" | "note_only"
    total_students: int
    present_count: int
    absent_count: int
    manual_review_count: int
    pending_count: int
    notes: List[ClassLogNoteOut] = []


class ClassLogListResponse(BaseModel):
    items: List[ClassLogEntryOut]
    total: int
