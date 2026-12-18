"""SQLAlchemy ORM models package."""

from app.models.academic import AcademicClass, AcademicYear, Department, Section, Semester
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.faculty_features import ClassLogNote, SimulatedStudentActivity
from app.models.notifications_sos import EmergencyContact, Notification, SosIncident
from app.models.student import StudentProfile
from app.models.timetable import (
    ActivityLog,
    ExtractionJob,
    Timetable,
    TimetableEntry,
    TimetableRecipient,
    TimetableVersion,
)
from app.models.user import RevokedToken, User, UserRole

__all__ = [
    "AcademicClass",
    "AcademicYear",
    "ActivityLog",
    "AttendanceRecord",
    "AttendanceSession",
    "ClassLogNote",
    "Department",
    "EmergencyContact",
    "ExtractionJob",
    "Notification",
    "RevokedToken",
    "Section",
    "Semester",
    "SimulatedStudentActivity",
    "SosIncident",
    "StudentProfile",
    "TeacherAssignment",
    "TeacherProfile",
    "Timetable",
    "TimetableEntry",
    "TimetableRecipient",
    "TimetableVersion",
    "User",
    "UserRole",
]
