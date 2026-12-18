"""Student profile, academic linkage, biometric consent, and face reference embedding model."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StudentProfile(Base):
    """Student academic profile and privacy-controlled face reference status."""

    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    student_code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    batch: Mapped[str | None] = mapped_column(String(40), nullable=True)

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
    )
    class_id: Mapped[int | None] = mapped_column(
        ForeignKey("classes.id", ondelete="SET NULL"),
        nullable=True,
    )
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Biometric consent & privacy governance
    biometric_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    manual_attendance_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Reference face enrollment state & embedding (never returned in public API responses)
    face_enrollment_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="not_enrolled",
    )
    face_enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    preprocessing_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reference_image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reference_embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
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

    user = relationship("User", back_populates="student_profile")
    department = relationship("Department")
    academic_year = relationship("AcademicYear")
    academic_class = relationship("AcademicClass")
    section = relationship("Section")
