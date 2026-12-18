"""Schemas for PostgreSQL in-app notifications, SOS incidents, and authorised emergency contacts."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class NotificationOut(BaseModel):
    id: int
    recipient_user_id: int
    sender_user_id: Optional[int] = None
    sender_name: Optional[str] = None
    notification_type: str
    title: str
    message: str
    related_entity_type: Optional[str] = None
    related_incident_id: Optional[int] = None
    related_record_id: Optional[int] = None
    is_read: bool
    read_at: Optional[datetime] = None
    acknowledgement_status: Optional[str] = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: List[NotificationOut]
    total: int
    unread_count: int


class EmergencyContactCandidateOut(BaseModel):
    user_id: int
    full_name: str
    email: str
    role: str


class EmergencyContactCreateRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    role_label: str = Field(..., min_length=2, max_length=100)


class EmergencyContactOut(BaseModel):
    id: int
    department_id: int
    department_name: str
    user_id: int
    full_name: str
    email: str
    user_role: str
    role_label: str
    is_active: bool
    created_at: datetime


class StudentSosCreateRequest(BaseModel):
    emergency_category: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=1000)


class FacultySosCreateRequest(BaseModel):
    emergency_category: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=1000)


class SosResolveRequest(BaseModel):
    resolution_details: str = Field(..., min_length=3, max_length=1000)


class SosIncidentOut(BaseModel):
    id: int
    sender_user_id: int
    sender_name: str
    sender_role: str
    student_id: Optional[int] = None
    student_code: Optional[str] = None
    faculty_id: Optional[int] = None
    teacher_code: Optional[str] = None
    department_id: int
    department_name: str
    class_id: Optional[int] = None
    class_name: Optional[str] = None
    section_id: Optional[int] = None
    section_name: Optional[str] = None
    assigned_faculty_name: Optional[str] = None
    emergency_category: str
    description: Optional[str] = None
    status: str  # "open" | "acknowledged" | "resolved"
    recipient_count: int
    can_manage: bool
    acknowledged_by_name: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved_by_name: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolution_details: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SosListResponse(BaseModel):
    items: List[SosIncidentOut]
    total: int
    unresolved_count: int
