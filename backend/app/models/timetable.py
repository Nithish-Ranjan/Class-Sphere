"""Timetable, version history, recipient delivery, and audit activity models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Timetable(Base):
    """Canonical timetable record for a unique academic scope."""

    __tablename__ = "timetables"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "semester_id",
            "department_id",
            "class_id",
            "section_id",
            name="uq_timetable_academic_scope",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
    )
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        nullable=False,
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    current_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="SET NULL", use_alter=True, name="fk_timetable_current_version"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="published")
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    academic_year = relationship("AcademicYear")
    semester = relationship("Semester")
    department = relationship("Department")
    academic_class = relationship("AcademicClass")
    section = relationship("Section")
    created_by = relationship("User")
    versions = relationship(
        "TimetableVersion",
        back_populates="timetable",
        foreign_keys="TimetableVersion.timetable_id",
        order_by="TimetableVersion.version_number.desc()",
        cascade="all, delete-orphan",
    )


class TimetableVersion(Base):
    """Immutable version snapshot of a published timetable file."""

    __tablename__ = "timetable_versions"
    __table_args__ = (
        UniqueConstraint("timetable_id", "version_number", name="uq_timetable_version_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_id: Mapped[int] = mapped_column(
        ForeignKey("timetables.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    publication_status: Mapped[str] = mapped_column(String(30), nullable=False, default="published")
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    verification_status: Mapped[str] = mapped_column(String(30), nullable=False, default="verified")
    hod_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    extraction_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    verification_report: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    published_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    timetable = relationship(
        "Timetable",
        back_populates="versions",
        foreign_keys=[timetable_id],
    )
    published_by = relationship("User")
    recipients = relationship(
        "TimetableRecipient",
        back_populates="timetable_version",
        cascade="all, delete-orphan",
    )
    entries = relationship(
        "TimetableEntry",
        back_populates="timetable_version",
        order_by="TimetableEntry.sort_order.asc()",
        cascade="all, delete-orphan",
    )


class TimetableEntry(Base):
    """Structured verified schedule slot belonging to a timetable version."""

    __tablename__ = "timetable_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_version_id: Mapped[int] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False)
    period_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    period_range: Mapped[str | None] = mapped_column(String(30), nullable=True)
    start_time: Mapped[str] = mapped_column(String(16), nullable=False)
    end_time: Mapped[str] = mapped_column(String(16), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    subject_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    teacher_name: Mapped[str] = mapped_column(String(150), nullable=False)
    teacher_id: Mapped[int | None] = mapped_column(
        ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    batch: Mapped[str | None] = mapped_column(String(40), nullable=True)
    room: Mapped[str | None] = mapped_column(String(80), nullable=True)
    session_group: Mapped[str | None] = mapped_column(String(80), nullable=True)
    activity_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="lecture", server_default="lecture"
    )
    room_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence_status: Mapped[str] = mapped_column(String(30), nullable=False, default="certain")
    needs_manual_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    timetable_version = relationship("TimetableVersion", back_populates="entries")
    teacher = relationship("TeacherProfile")


class TimetableRecipient(Base):
    """Records each distinct faculty recipient notified for a timetable version."""

    __tablename__ = "timetable_recipients"
    __table_args__ = (
        UniqueConstraint("timetable_version_id", "teacher_id", name="uq_version_recipient"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_version_id: Mapped[int] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    delivery_status: Mapped[str] = mapped_column(String(30), nullable=False, default="delivered")
    notified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    timetable_version = relationship("TimetableVersion", back_populates="recipients")
    teacher = relationship("TeacherProfile")


class ActivityLog(Base):
    """Audit trail for HOD dashboard recent activity and governance."""

    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    actor = relationship("User")


class ExtractionJob(Base):
    """Persisted background job for asynchronous Gemini timetable extraction."""

    __tablename__ = "extraction_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, index=True)
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"),
        nullable=False,
    )
    semester_id: Mapped[int] = mapped_column(
        ForeignKey("semesters.id", ondelete="CASCADE"),
        nullable=False,
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
    )
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_temp_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    status_message: Mapped[str] = mapped_column(String(255), nullable=False, default="Queued for extraction")
    failure_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    model_used: Mapped[str | None] = mapped_column(String(80), nullable=True)
    result_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_by = relationship("User")
