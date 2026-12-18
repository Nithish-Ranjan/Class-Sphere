"""Student Portal services: minimalistic dashboard, activity history, comparison, and demo-only seeding."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.models.attendance import AttendanceRecord
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.faculty_features import SimulatedStudentActivity
from app.models.notifications_sos import Notification
from app.models.student import StudentProfile
from app.models.timetable import Timetable, TimetableVersion
from app.schemas.activity_demo import (
    SIMULATED_DEMO_NOTICE,
    ActivityComparisonResponse,
    CategoryCountItem,
    GroupActivityBreakdown,
    SimulatedActivityItemOut,
    SimulatedGenerateResponse,
)
from app.schemas.student_portal import (
    StudentActivityHighlightsOut,
    StudentActivityResponse,
    StudentAttendanceSummaryOut,
    StudentDashboardResponse,
    StudentNotificationSnippetOut,
    StudentTimetableSlotOut,
)
from app.services.activity_demo_service import DEMO_CATEGORIES, _serialize_demo_item
from app.services.student_service import _attendance_record_counts_map, _serialize_student
from app.services.timetable_validator import _parse_time_to_minutes

# Curated multi-day, multi-session simulated samples covering all 4 supported categories
STUDENT_DEMO_BLUEPRINT: list[tuple[int, str, str, int, int]] = [
    # (day_offset, category, summary, duration_minutes, event_count)
    (0, "Attentive", "Simulated focused lecture participation and note-taking.", 38, 1),
    (1, "Attentive", "Simulated lab demonstration engagement and question answering.", 42, 1),
    (1, "Talking", "Simulated brief peer discussion during group exercise.", 6, 2),
    (2, "Phone usage", "Simulated brief handheld device check during transition.", 3, 2),
    (2, "Attentive", "Simulated sustained attention across morning theory period.", 44, 1),
    (3, "Other classroom activity", "Simulated whiteboard collaboration and notebook review.", 14, 1),
    (3, "Talking", "Simulated team coordination while working on project task.", 8, 3),
    (4, "Attentive", "Simulated active participation in problem-solving session.", 40, 1),
    (4, "Phone usage", "Simulated phone interaction noted between lecture segments.", 4, 1),
    (5, "Other classroom activity", "Simulated practical lab setup and peer demonstration.", 18, 2),
]


def _query_student_activities(
    db: Session,
    *,
    student: StudentProfile,
    category: Optional[str] = None,
    subject_name: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    demo_only: bool = False,
) -> list[SimulatedStudentActivity]:
    stmt = (
        select(SimulatedStudentActivity)
        .options(
            joinedload(SimulatedStudentActivity.student).joinedload(StudentProfile.user),
            joinedload(SimulatedStudentActivity.academic_class),
            joinedload(SimulatedStudentActivity.section),
        )
        .where(SimulatedStudentActivity.student_id == student.id)
        .order_by(SimulatedStudentActivity.recorded_at.desc(), SimulatedStudentActivity.id.desc())
    )
    if demo_only:
        stmt = stmt.where(SimulatedStudentActivity.is_simulated.is_(True))
    if category and category.strip():
        stmt = stmt.where(SimulatedStudentActivity.activity_category == category.strip())
    if subject_name and subject_name.strip():
        stmt = stmt.where(SimulatedStudentActivity.subject_name.ilike(f"%{subject_name.strip()}%"))
    if date_from is not None:
        stmt = stmt.where(
            SimulatedStudentActivity.recorded_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        stmt = stmt.where(
            SimulatedStudentActivity.recorded_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        )
    return list(db.execute(stmt).scalars().all())


def _group_student_activity(
    rows: list[SimulatedStudentActivity],
    key_fn,
    label_fn,
    sublabel_fn,
    *,
    sort_chronological: bool = False,
) -> list[GroupActivityBreakdown]:
    cat_names = [c[0] for c in DEMO_CATEGORIES]
    buckets: dict[str, list[SimulatedStudentActivity]] = defaultdict(list)
    labels: dict[str, str] = {}
    sublabels: dict[str, Optional[str]] = {}
    for row in rows:
        k = key_fn(row)
        buckets[k].append(row)
        labels[k] = label_fn(row)
        sublabels[k] = sublabel_fn(row)

    out: list[GroupActivityBreakdown] = []
    for k, grp in buckets.items():
        counts = {name: 0 for name in cat_names}
        for gr in grp:
            counts[gr.activity_category] = counts.get(gr.activity_category, 0) + 1
        gtot = len(grp)
        attentive_pct = None if gtot < 2 else round((counts.get("Attentive", 0) / gtot) * 100.0, 1)
        out.append(
            GroupActivityBreakdown(
                group_key=k,
                label=labels[k],
                sublabel=sublabels[k],
                total_events=gtot,
                category_counts=counts,
                attentive_share_pct=attentive_pct,
            )
        )
    if sort_chronological:
        out.sort(key=lambda item: item.group_key)
    else:
        out.sort(key=lambda item: (-item.total_events, item.label))
    return out


def get_student_dashboard(
    db: Session,
    *,
    student: StudentProfile,
    reference_dt: Optional[datetime] = None,
) -> StudentDashboardResponse:
    """Assemble the minimalistic Student Dashboard from live DB records (no invented timetables)."""
    now_local = reference_dt or datetime.now()
    today_day = now_local.strftime("%A")

    # 1. Published timetable slots for today (only if student is enrolled in a class & section)
    todays_slots: list[StudentTimetableSlotOut] = []
    if student.class_id is not None and student.section_id is not None:
        timetables = list(
            db.execute(
                select(Timetable)
                .options(joinedload(Timetable.versions).joinedload(TimetableVersion.entries))
                .where(
                    Timetable.academic_year_id == student.academic_year_id,
                    Timetable.class_id == student.class_id,
                    Timetable.section_id == student.section_id,
                    Timetable.status == "published",
                )
            )
            .unique()
            .scalars()
            .all()
        )
        for tt in timetables:
            latest = next((v for v in tt.versions if v.is_latest), None)
            if not latest:
                continue
            for entry in latest.entries:
                if entry.day_of_week.lower() != today_day.lower():
                    continue
                if entry.batch and student.batch and entry.batch.upper() != student.batch.upper():
                    continue
                if entry.batch and not student.batch:
                    continue
                todays_slots.append(
                    StudentTimetableSlotOut(
                        entry_id=entry.id,
                        day_of_week=entry.day_of_week,
                        start_time=entry.start_time,
                        end_time=entry.end_time,
                        subject_name=entry.subject_name,
                        subject_code=entry.subject_code,
                        teacher_name=entry.teacher_name,
                        room=entry.room,
                        batch=entry.batch,
                        activity_type=entry.activity_type,
                    )
                )
        todays_slots.sort(key=lambda s: (_parse_time_to_minutes(s.start_time)[0] or 9999, s.subject_name))

    # 2. Real attendance summary
    att_rows = list(
        db.execute(
            select(AttendanceRecord.final_status).where(AttendanceRecord.student_id == student.id)
        )
        .scalars()
        .all()
    )
    att_summary = StudentAttendanceSummaryOut(
        total_sessions=len(att_rows),
        present_count=sum(1 for st in att_rows if st == "present"),
        not_sure_count=sum(1 for st in att_rows if st == "not_sure"),
        absent_count=sum(1 for st in att_rows if st == "absent"),
        pending_count=sum(1 for st in att_rows if st == "pending"),
    )

    # 3. Recent real notifications
    notif_rows = list(
        db.execute(
            select(Notification)
            .where(Notification.recipient_user_id == student.user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(4)
        )
        .scalars()
        .all()
    )
    recent_notifications = [
        StudentNotificationSnippetOut(
            id=n.id,
            notification_type=n.notification_type,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at,
        )
        for n in notif_rows
    ]

    # 4. Important activity highlights (strictly labeled DEMO DATA if simulated)
    act_rows = _query_student_activities(db, student=student)
    cat_counts: dict[str, int] = {name: 0 for name, _ in DEMO_CATEGORIES}
    for r in act_rows:
        cat_counts[r.activity_category] = cat_counts.get(r.activity_category, 0) + 1
    highlights = StudentActivityHighlightsOut(
        is_simulated_demo=any(r.is_simulated for r in act_rows) or not act_rows,
        notice=SIMULATED_DEMO_NOTICE,
        total_records=len(act_rows),
        category_counts=cat_counts,
        latest_items=[_serialize_demo_item(r) for r in act_rows[:3]],
    )

    counts_map = _attendance_record_counts_map(db, [student.id])
    return StudentDashboardResponse(
        profile=_serialize_student(student, counts_map.get(student.id, 0)),
        today_day=today_day,
        today_date=now_local.date(),
        todays_timetable=todays_slots,
        attendance_summary=att_summary,
        recent_notifications=recent_notifications,
        activity_highlights=highlights,
    )


def get_student_activity_view(
    db: Session,
    *,
    student: StudentProfile,
    category: Optional[str] = None,
    subject_name: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> StudentActivityResponse:
    """Return detailed Student Activity log, category summary, date-wise and class-wise views."""
    rows = _query_student_activities(
        db,
        student=student,
        category=category,
        subject_name=subject_name,
        date_from=date_from,
        date_to=date_to,
    )
    total = len(rows)
    demo_count = sum(1 for r in rows if r.is_simulated)
    genuine_count = total - demo_count

    cat_names = [c[0] for c in DEMO_CATEGORIES]
    cat_counts: dict[str, int] = {name: 0 for name in cat_names}
    for r in rows:
        cat_counts[r.activity_category] = cat_counts.get(r.activity_category, 0) + 1

    category_summary = [
        CategoryCountItem(
            category=name,
            count=cat_counts.get(name, 0),
            percentage=None if total < 5 or total == 0 else round((cat_counts.get(name, 0) / total) * 100.0, 1),
        )
        for name in cat_names
    ]

    by_date = _group_student_activity(
        rows,
        lambda r: r.recorded_at.date().isoformat(),
        lambda r: r.recorded_at.date().isoformat(),
        lambda r: f"{len({x.subject_name for x in rows if x.recorded_at.date() == r.recorded_at.date()})} subject(s)",
        sort_chronological=True,
    )
    by_class = _group_student_activity(
        rows,
        lambda r: f"{r.class_id}:{r.section_id}:{r.subject_name}",
        lambda r: f"{r.subject_name} ({r.academic_class.code} • {r.section.name})",
        lambda r: r.academic_class.name,
    )

    return StudentActivityResponse(
        is_simulated_demo=demo_count > 0 or total == 0,
        notice=SIMULATED_DEMO_NOTICE,
        total=total,
        demo_count=demo_count,
        genuine_count=genuine_count,
        category_summary=category_summary,
        by_date=by_date,
        by_class=by_class,
        items=[_serialize_demo_item(r) for r in rows],
    )


def get_student_activity_comparison(
    db: Session,
    *,
    student: StudentProfile,
    category: Optional[str] = None,
    subject_name: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> ActivityComparisonResponse:
    """Return date-wise, session-wise, and category-wise comparisons for Student Activity."""
    rows = _query_student_activities(
        db,
        student=student,
        category=category,
        subject_name=subject_name,
        date_from=date_from,
        date_to=date_to,
    )
    total = len(rows)
    insufficient = total < 5

    cat_names = [c[0] for c in DEMO_CATEGORIES]
    cat_counts: dict[str, int] = {name: 0 for name in cat_names}
    for r in rows:
        cat_counts[r.activity_category] = cat_counts.get(r.activity_category, 0) + 1

    category_distribution = [
        CategoryCountItem(
            category=name,
            count=cat_counts.get(name, 0),
            percentage=None if insufficient or total == 0 else round((cat_counts.get(name, 0) / total) * 100.0, 1),
        )
        for name in cat_names
    ]

    by_date = _group_student_activity(
        rows,
        lambda r: r.recorded_at.date().isoformat(),
        lambda r: r.recorded_at.date().isoformat(),
        lambda r: f"{r.academic_class.code} • {r.section.name}",
        sort_chronological=True,
    )
    by_session = _group_student_activity(
        rows,
        lambda r: r.session_label,
        lambda r: r.session_label,
        lambda r: r.recorded_at.date().isoformat(),
    )
    by_class_section = _group_student_activity(
        rows,
        lambda r: f"{r.class_id}:{r.section_id}:{r.subject_name}",
        lambda r: f"{r.subject_name} ({r.academic_class.code})",
        lambda r: r.section.name,
    )

    return ActivityComparisonResponse(
        is_simulated_demo=True,
        notice=SIMULATED_DEMO_NOTICE,
        date_from=date_from,
        date_to=date_to,
        total_records=total,
        insufficient_data_for_percentages=insufficient,
        category_distribution=category_distribution,
        by_student=[],
        by_class_section=by_class_section,
        by_session=by_session,
        by_date=by_date,
    )


def seed_demo_activities_for_student(
    db: Session,
    *,
    student: StudentProfile,
) -> SimulatedGenerateResponse:
    """
    Idempotently seed DEMO / SIMULATED activity records ONLY in `simulated_student_activities`
    for an existing student using existing classes and existing faculty. Never creates demo
    student accounts or duplicates existing demo_keys.
    """
    if student.class_id is None or student.section_id is None:
        return SimulatedGenerateResponse(
            created_count=0,
            message="Student has no active class/section enrollment for class-scoped demo samples.",
        )

    assignments = list(
        db.execute(
            select(TeacherAssignment)
            .where(
                TeacherAssignment.academic_year_id == student.academic_year_id,
                TeacherAssignment.class_id == student.class_id,
                TeacherAssignment.section_id == student.section_id,
            )
            .order_by(TeacherAssignment.id.asc())
        )
        .scalars()
        .all()
    )

    fallback_teacher: TeacherProfile | None = None
    if not assignments:
        fallback_teacher = (
            db.execute(
                select(TeacherProfile)
                .where(
                    TeacherProfile.department_id == student.department_id,
                    TeacherProfile.is_active.is_(True),
                )
                .order_by(TeacherProfile.id.asc())
            )
            .scalars()
            .first()
        )
        if not fallback_teacher:
            return SimulatedGenerateResponse(
                created_count=0,
                message="No active faculty profile found in department to anchor simulated activity rows.",
            )

    now_utc = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    created = 0

    for idx, (day_offset, cat_name, summary, duration_mins, ev_count) in enumerate(STUDENT_DEMO_BLUEPRINT):
        demo_key = f"stu-demo:{student.id}:{idx}"
        existing = db.execute(
            select(SimulatedStudentActivity.id).where(SimulatedStudentActivity.demo_key == demo_key)
        ).scalar_one_or_none()
        if existing is not None:
            continue

        if assignments:
            assign = assignments[idx % len(assignments)]
            faculty_id = assign.teacher_id
            subj_name = assign.subject_name
        else:
            faculty_id = fallback_teacher.id  # type: ignore[union-attr]
            subj_name = "Department Seminar"

        recorded_at = now_utc - timedelta(days=day_offset, hours=(idx % 4) + 1)
        db.add(
            SimulatedStudentActivity(
                student_id=student.id,
                faculty_id=faculty_id,
                class_id=student.class_id,
                section_id=student.section_id,
                subject_name=subj_name,
                session_label=f"{subj_name} • Session {len(STUDENT_DEMO_BLUEPRINT) - idx}",
                activity_category=cat_name,
                activity_summary=f"[DEMO DATA] {summary}",
                duration_minutes=duration_mins,
                event_count=ev_count,
                recorded_at=recorded_at,
                is_simulated=True,
                data_source="DEMO DATA — SIMULATED",
                demo_key=demo_key,
            )
        )
        created += 1

    db.commit()
    return SimulatedGenerateResponse(
        created_count=created,
        message=(
            f"Loaded {created} simulated demonstration activity record(s)."
            if created > 0
            else "Simulated demonstration activity records are already loaded (0 duplicates created)."
        ),
    )


def reset_demo_activities_for_student(db: Session, *, student: StudentProfile) -> int:
    """
    Controlled reset: deletes ONLY `is_simulated=True` demo rows for this student,
    strictly preserving genuine (`is_simulated=False`) activity records and all other modules.
    """
    res = db.execute(
        delete(SimulatedStudentActivity).where(
            SimulatedStudentActivity.student_id == student.id,
            SimulatedStudentActivity.is_simulated.is_(True),
        )
    )
    db.commit()
    return int(res.rowcount or 0)
