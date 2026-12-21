"""Attendance session and two-photo verification record models."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class AttendanceSession(Base):
    """Faculty-initiated attendance window tied to a class, section, subject, and optional timetable slot."""

    __tablename__ = "attendance_sessions"
    __table_args__ = (
        Index(
            "ix_unique_open_attendance_entry",
            "faculty_id",
            "class_id",
            "section_id",
            "subject_name",
            "session_date",
            unique=True,
            postgresql_where=text("status = 'open'"),
            sqlite_where=text("status = 'open'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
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
    timetable_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_entries.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    subject_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    batch: Mapped[str | None] = mapped_column(String(40), nullable=True)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")

    # Classroom photograph verification storage & cached embeddings (private backend only)
    classroom_photo_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    classroom_photo_uploaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    classroom_faces_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    classroom_usable_faces: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    classroom_unidentified_faces: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    classroom_image_width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    classroom_image_height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    classroom_processing_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    classroom_face_embeddings: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True
    )
    classroom_extraction_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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

    faculty = relationship("TeacherProfile")
    academic_year = relationship("AcademicYear")
    semester = relationship("Semester")
    department = relationship("Department")
    academic_class = relationship("AcademicClass")
    section = relationship("Section")
    timetable_entry = relationship("TimetableEntry")
    records = relationship(
        "AttendanceRecord",
        back_populates="session",
        cascade="all, delete-orphan",
    )


class AttendanceRecord(Base):
    """Per-student attendance outcome, two-photo verification scores, and manual review audit trail."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("student_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    faculty_id: Mapped[int] = mapped_column(
        ForeignKey("teacher_profiles.id", ondelete="RESTRICT"),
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
    timetable_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_entries.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    selfie_image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    selfie_embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    selfie_preprocessing_version: Mapped[str | None] = mapped_column(String(64), nullable=True)

    selfie_verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending"
    )
    selfie_similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    classroom_verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending"
    )
    classroom_similarity_ref: Mapped[float | None] = mapped_column(Float, nullable=True)
    classroom_similarity_selfie: Mapped[float | None] = mapped_column(Float, nullable=True)
    classroom_face_index: Mapped[int | None] = mapped_column(Integer, nullable=True)

    final_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    manual_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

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

    session = relationship("AttendanceSession", back_populates="records")
    student = relationship("StudentProfile")
    faculty = relationship("TeacherProfile")
    reviewed_by = relationship("User")
