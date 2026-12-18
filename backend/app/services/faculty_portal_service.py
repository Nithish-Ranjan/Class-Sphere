"""Faculty Dashboard, HOD-linked Timetable, and Class Assignment read services."""

from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password, verify_password
from app.models.attendance import AttendanceSession
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.notifications_sos import Notification, SosIncident
from app.models.student import StudentProfile
from app.models.timetable import Timetable, TimetableEntry, TimetableVersion
from app.models.user import User
from app.schemas.faculty_portal import (
    FacultyAssignmentSummaryOut,
    FacultyAttendanceSummaryOut,
    FacultyDashboardResponse,
    FacultyPendingSessionOut,
    FacultyProfileOut,
    FacultyProfileUpdateRequest,
    FacultyTimetableResponse,
    FacultyTimetableSlotOut,
)
from app.services.activity_service import record_activity
from app.services.timetable_validator import (
    _normalize_text,
    _parse_time_to_minutes,
    _split_staff_names,
    _strip_teacher_titles,
)

DAY_ORDER = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}


def _entry_belongs_to_teacher(entry: TimetableEntry, teacher: TeacherProfile) -> bool:
    """Match a published TimetableEntry to the signed-in TeacherProfile (supporting co-taught labs)."""
    if entry.teacher_id is not None and entry.teacher_id == teacher.id:
        return True

    teacher_full = _normalize_text(teacher.full_name)
    teacher_stripped = _strip_teacher_titles(teacher.full_name)

    raw_name = (entry.teacher_name or "").strip()
    if not raw_name:
        return False

    parts = _split_staff_names(raw_name)
    # Single-instructor entries with explicit teacher_id match strictly by ID
    if entry.teacher_id is not None and len(parts) <= 1:
        return False

    for candidate in [raw_name, *parts]:
        if _normalize_text(candidate) == teacher_full:
            return True
        if teacher_stripped and _strip_teacher_titles(candidate) == teacher_stripped:
            return True
    return False


def get_faculty_assignments_summary(db: Session, teacher: TeacherProfile) -> list[FacultyAssignmentSummaryOut]:
    """Return all HOD-configured TeacherAssignments for this faculty member with enrolled counts."""
    assignments = list(
        db.execute(
            select(TeacherAssignment)
            .options(
                joinedload(TeacherAssignment.academic_year),
                joinedload(TeacherAssignment.semester),
                joinedload(TeacherAssignment.academic_class),
                joinedload(TeacherAssignment.section),
            )
            .where(TeacherAssignment.teacher_id == teacher.id)
        )
        .scalars()
        .all()
    )

    if not assignments:
        return []

    student_counts_rows = db.execute(
        select(
            StudentProfile.academic_year_id,
            StudentProfile.class_id,
            StudentProfile.section_id,
            func.count(StudentProfile.id),
        )
        .where(StudentProfile.is_active.is_(True))
        .group_by(
            StudentProfile.academic_year_id,
            StudentProfile.class_id,
            StudentProfile.section_id,
        )
    ).all()
    count_map = {
        (row[0], row[1], row[2]): int(row[3])
        for row in student_counts_rows
    }

    items = [
        FacultyAssignmentSummaryOut(
            assignment_id=a.id,
            academic_year_id=a.academic_year_id,
            academic_year_label=a.academic_year.label,
            semester_id=a.semester_id,
            semester_name=a.semester.name,
            class_id=a.class_id,
            class_name=a.academic_class.name,
            class_code=a.academic_class.code,
            section_id=a.section_id,
            section_name=a.section.name,
            subject_name=a.subject_name,
            subject_code=a.subject_code,
            student_count=count_map.get((a.academic_year_id, a.class_id, a.section_id), 0),
        )
        for a in assignments
    ]
    items.sort(key=lambda item: (item.class_name, item.section_name, item.subject_name))
    return items


def get_faculty_timetable(
    db: Session,
    teacher: TeacherProfile,
    *,
    reference_dt: Optional[datetime] = None,
) -> FacultyTimetableResponse:
    """
    Retrieve the signed-in faculty member's published timetable slots across all HOD timetables.
    Never returns unassigned classes or invents fallback rows.
    """
    now_local = reference_dt or datetime.now()
    today_day = now_local.strftime("%A")

    assignments = get_faculty_assignments_summary(db, teacher)

    timetables = list(
        db.execute(
            select(Timetable)
            .options(
                joinedload(Timetable.academic_year),
                joinedload(Timetable.semester),
                joinedload(Timetable.academic_class),
                joinedload(Timetable.section),
                joinedload(Timetable.versions).joinedload(TimetableVersion.entries),
            )
            .where(Timetable.status == "published")
        )
        .unique()
        .scalars()
        .all()
    )

    slots: list[FacultyTimetableSlotOut] = []
    for tt in timetables:
        if not tt.versions:
            continue
        latest = next((v for v in tt.versions if v.is_latest), None)
        if not latest:
            continue

        for entry in latest.entries:
            if not _entry_belongs_to_teacher(entry, teacher):
                continue

            slots.append(
                FacultyTimetableSlotOut(
                    entry_id=entry.id,
                    timetable_id=tt.id,
                    timetable_version_id=latest.id,
                    academic_year_id=tt.academic_year_id,
                    academic_year_label=tt.academic_year.label,
                    semester_id=tt.semester_id,
                    semester_name=tt.semester.name,
                    class_id=tt.class_id,
                    class_name=tt.academic_class.name,
                    class_code=tt.academic_class.code,
                    section_id=tt.section_id,
                    section_name=tt.section.name,
                    day_of_week=entry.day_of_week,
                    period_number=entry.period_number,
                    period_range=entry.period_range,
                    start_time=entry.start_time,
                    end_time=entry.end_time,
                    subject_name=entry.subject_name,
                    subject_code=entry.subject_code,
                    batch=entry.batch,
                    room=entry.room,
                    activity_type=entry.activity_type,
                    is_today=entry.day_of_week.lower() == today_day.lower(),
                )
            )

    slots.sort(
        key=lambda s: (
            DAY_ORDER.get(s.day_of_week, 99),
            _parse_time_to_minutes(s.start_time)[0] or 9999,
            s.period_number if s.period_number is not None else 999,
            s.batch or "",
            s.class_name,
            s.section_name,
        )
    )

    config_msg: Optional[str] = None
    if not assignments and not slots:
        config_msg = (
            "No subjects or classes have been assigned to your faculty profile yet. "
            "Contact your HOD to configure faculty assignments and publish timetables."
        )
    elif assignments and not slots:
        config_msg = (
            f"You have {len(assignments)} HOD subject assignment(s), but no published "
            "timetable slots currently reference your schedule. Ask your HOD to publish "
            "the corresponding class timetable."
        )

    return FacultyTimetableResponse(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        teacher_code=teacher.teacher_code,
        department_name=teacher.department.name,
        slots=slots,
        assignments=assignments,
        configuration_message=config_msg,
    )


def get_faculty_dashboard(
    db: Session,
    teacher: TeacherProfile,
    *,
    reference_dt: Optional[datetime] = None,
) -> FacultyDashboardResponse:
    """Assemble the minimalistic Faculty Dashboard from live database & HOD timetable records."""
    now_local = reference_dt or datetime.now()
    today_day = now_local.strftime("%A")
    now_hhmm = now_local.strftime("%H:%M")

    tt_res = get_faculty_timetable(db, teacher, reference_dt=now_local)
    todays_classes = [s for s in tt_res.slots if s.day_of_week.lower() == today_day.lower()]

    upcoming = [s for s in todays_classes if s.end_time > now_hhmm]
    next_class = upcoming[0] if upcoming else None

    teacher_sessions = list(
        db.execute(
            select(AttendanceSession)
            .options(
                joinedload(AttendanceSession.academic_class),
                joinedload(AttendanceSession.section),
                joinedload(AttendanceSession.records),
            )
            .where(AttendanceSession.faculty_id == teacher.id)
            .order_by(AttendanceSession.started_at.desc())
        )
        .unique()
        .scalars()
        .all()
    )

    today_date_val = now_local.date()
    today_sessions = [s for s in teacher_sessions if s.session_date == today_date_val]
    present_count = sum(
        1 for s in today_sessions for r in s.records if r.final_status == "present"
    )
    not_sure_count = sum(
        1 for s in today_sessions for r in s.records if r.final_status == "not_sure"
    )
    absent_count = sum(
        1 for s in today_sessions for r in s.records if r.final_status == "absent"
    )

    pending_sessions: list[FacultyPendingSessionOut] = []
    for s in teacher_sessions:
        unreviewed_cnt = sum(
            1 for r in s.records if r.final_status == "not_sure" and r.manual_review_required
        )
        if s.status == "open" or unreviewed_cnt > 0:
            pending_sessions.append(
                FacultyPendingSessionOut(
                    session_id=s.id,
                    subject_name=s.subject_name,
                    class_name=s.academic_class.name,
                    section_name=s.section.name,
                    status=s.status,
                    not_sure_count=unreviewed_cnt,
                )
            )

    unread_notifications_count = 0
    unresolved_sos_count = 0
    if teacher.user_id is not None:
        unread_notifications_count = int(
            db.execute(
                select(func.count(Notification.id)).where(
                    Notification.recipient_user_id == teacher.user_id,
                    Notification.is_read.is_(False),
                )
            ).scalar_one()
            or 0
        )
        sos_rows = list(
            db.execute(
                select(SosIncident).where(SosIncident.status != "resolved")
            )
            .scalars()
            .all()
        )
        unresolved_sos_count = sum(
            1 for inc in sos_rows if teacher.user_id in (inc.recipient_user_ids or [])
        )

    return FacultyDashboardResponse(
        teacher_id=teacher.id,
        teacher_name=teacher.full_name,
        teacher_code=teacher.teacher_code,
        designation=teacher.designation,
        department_name=teacher.department.name,
        department_code=teacher.department.code,
        today_day=today_day,
        today_date=today_date_val,
        todays_classes=todays_classes,
        next_scheduled_class=next_class,
        todays_attendance_summary=FacultyAttendanceSummaryOut(
            sessions_today=len(today_sessions),
            open_sessions=sum(1 for s in today_sessions if s.status == "open"),
            closed_sessions=sum(1 for s in today_sessions if s.status == "closed"),
            present_count=present_count,
            not_sure_count=not_sure_count,
            absent_count=absent_count,
        ),
        pending_attendance_sessions=pending_sessions,
        important_notifications_count=unread_notifications_count,
        unresolved_sos_count=unresolved_sos_count,
        assigned_subjects_count=len(tt_res.assignments),
        configuration_message=tt_res.configuration_message,
    )


def get_faculty_profile(db: Session, *, teacher: TeacherProfile, user: User) -> FacultyProfileOut:
    """Return the signed-in faculty profile combined with existing HOD subject assignments."""
    assignments = get_faculty_assignments_summary(db, teacher)
    return FacultyProfileOut(
        teacher_id=teacher.id,
        user_id=user.id,
        teacher_code=teacher.teacher_code,
        full_name=teacher.full_name,
        email=teacher.email,
        phone_number=teacher.phone_number,
        department_id=teacher.department_id,
        department_name=teacher.department.name,
        department_code=teacher.department.code,
        designation=teacher.designation,
        specialization=teacher.specialization,
        role=user.role.value,
        is_active=teacher.is_active and user.is_active,
        created_at=teacher.created_at,
        assignments=assignments,
    )


def update_faculty_profile(
    db: Session,
    *,
    teacher: TeacherProfile,
    user: User,
    payload: FacultyProfileUpdateRequest,
) -> FacultyProfileOut:
    """Allow faculty to update ONLY permitted personal fields (name, specialization, password)."""
    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Full name must be at least 2 characters.",
            )
        user.full_name = cleaned
        teacher.full_name = cleaned

    if payload.specialization is not None:
        cleaned_spec = payload.specialization.strip()
        teacher.specialization = cleaned_spec or None

    if payload.new_password is not None:
        if not payload.current_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is required to set a new password.",
            )
        if not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        user.password_hash = hash_password(payload.new_password)

    record_activity(
        db,
        actor_id=user.id,
        action="faculty_profile_updated",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=f"{teacher.full_name} updated Faculty profile details.",
    )
    db.commit()
    db.refresh(teacher)
    db.refresh(user)
    return get_faculty_profile(db, teacher=teacher, user=user)
