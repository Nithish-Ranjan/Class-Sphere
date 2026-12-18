"""Services for strictly labeled DEMO / SIMULATED student classroom activity."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.faculty_features import SimulatedStudentActivity
from app.models.student import StudentProfile
from app.schemas.activity_demo import (
    SIMULATED_DEMO_NOTICE,
    ActivityComparisonResponse,
    CategoryCountItem,
    GroupActivityBreakdown,
    SimulatedActivityItemOut,
    SimulatedActivityListResponse,
    SimulatedGenerateResponse,
)

DEMO_CATEGORIES = [
    ("Attentive", "Simulated note-taking and board focus sample."),
    ("Talking", "Simulated peer discussion sample during lecture transition."),
    ("Phone usage", "Simulated handheld device sample for demo comparison."),
    ("Other classroom activity", "Simulated group exercise / desk movement sample."),
]


def _serialize_demo_item(row: SimulatedStudentActivity) -> SimulatedActivityItemOut:
    return SimulatedActivityItemOut(
        id=row.id,
        student_id=row.student_id,
        student_code=row.student.student_code,
        student_name=row.student.user.full_name,
        class_id=row.class_id,
        class_name=row.academic_class.name,
        class_code=row.academic_class.code,
        section_id=row.section_id,
        section_name=row.section.name,
        subject_name=row.subject_name,
        session_label=row.session_label,
        activity_category=row.activity_category,
        activity_summary=row.activity_summary,
        duration_minutes=row.duration_minutes,
        event_count=row.event_count,
        recorded_at=row.recorded_at,
        is_simulated=row.is_simulated,
        data_source=row.data_source,
    )


def _teacher_assigned_scopes(db: Session, teacher: TeacherProfile) -> list[TeacherAssignment]:
    return list(
        db.execute(
            select(TeacherAssignment)
            .options(
                joinedload(TeacherAssignment.academic_class),
                joinedload(TeacherAssignment.section),
            )
            .where(TeacherAssignment.teacher_id == teacher.id)
        )
        .scalars()
        .all()
    )


def _enforce_assigned_scope(
    assignments: list[TeacherAssignment],
    *,
    class_id: Optional[int],
    section_id: Optional[int],
) -> None:
    if class_id is not None and not any(a.class_id == class_id for a in assignments):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view activity data for an unassigned class.",
        )
    if section_id is not None and not any(a.section_id == section_id for a in assignments):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view activity data for an unassigned section.",
        )


def _query_teacher_demo_activities(
    db: Session,
    *,
    teacher: TeacherProfile,
    class_id: Optional[int] = None,
    section_id: Optional[int] = None,
    student_id: Optional[int] = None,
    category: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> list[SimulatedStudentActivity]:
    assignments = _teacher_assigned_scopes(db, teacher)
    _enforce_assigned_scope(assignments, class_id=class_id, section_id=section_id)

    stmt = (
        select(SimulatedStudentActivity)
        .options(
            joinedload(SimulatedStudentActivity.student).joinedload(StudentProfile.user),
            joinedload(SimulatedStudentActivity.academic_class),
            joinedload(SimulatedStudentActivity.section),
        )
        .where(
            SimulatedStudentActivity.faculty_id == teacher.id,
            SimulatedStudentActivity.is_simulated.is_(True),
        )
        .order_by(SimulatedStudentActivity.recorded_at.desc(), SimulatedStudentActivity.id.desc())
    )

    if class_id is not None:
        stmt = stmt.where(SimulatedStudentActivity.class_id == class_id)
    if section_id is not None:
        stmt = stmt.where(SimulatedStudentActivity.section_id == section_id)
    if student_id is not None:
        stmt = stmt.where(SimulatedStudentActivity.student_id == student_id)
    if category and category.strip():
        stmt = stmt.where(SimulatedStudentActivity.activity_category == category.strip())
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(SimulatedStudentActivity.recorded_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(SimulatedStudentActivity.recorded_at <= end_dt)

    return list(db.execute(stmt).scalars().all())


def list_simulated_activities(
    db: Session,
    *,
    teacher: TeacherProfile,
    class_id: Optional[int] = None,
    section_id: Optional[int] = None,
    student_id: Optional[int] = None,
    category: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> SimulatedActivityListResponse:
    rows = _query_teacher_demo_activities(
        db,
        teacher=teacher,
        class_id=class_id,
        section_id=section_id,
        student_id=student_id,
        category=category,
        date_from=date_from,
        date_to=date_to,
    )
    items = [_serialize_demo_item(r) for r in rows]
    return SimulatedActivityListResponse(
        is_simulated_demo=True,
        notice=SIMULATED_DEMO_NOTICE,
        items=items,
        total=len(items),
    )


def generate_simulated_demo_activities(
    db: Session,
    *,
    teacher: TeacherProfile,
) -> SimulatedGenerateResponse:
    """
    Create deterministic DEMO / SIMULATED records ONLY for real students registered in this
    faculty member's HOD-assigned classes/sections. Never fabricates students or attendance.
    """
    assignments = _teacher_assigned_scopes(db, teacher)
    if not assignments:
        return SimulatedGenerateResponse(
            created_count=0,
            message="No HOD class assignments found for your profile; cannot generate simulated demo samples.",
        )

    existing_cnt = len(
        db.execute(
            select(SimulatedStudentActivity.id).where(
                SimulatedStudentActivity.faculty_id == teacher.id
            )
        )
        .scalars()
        .all()
    )
    if existing_cnt > 0:
        return SimulatedGenerateResponse(
            created_count=0,
            message=f"{existing_cnt} simulated demonstration record(s) already loaded.",
        )

    now_utc = datetime.now(timezone.utc)
    seen_pairs: set[tuple[int, int]] = set()
    created = 0

    for idx_a, assign in enumerate(assignments):
        scope_pair = (assign.class_id, assign.section_id)
        if scope_pair in seen_pairs:
            continue
        seen_pairs.add(scope_pair)

        students = list(
            db.execute(
                select(StudentProfile)
                .where(
                    StudentProfile.academic_year_id == assign.academic_year_id,
                    StudentProfile.class_id == assign.class_id,
                    StudentProfile.section_id == assign.section_id,
                    StudentProfile.is_active.is_(True),
                )
                .order_by(StudentProfile.student_code.asc())
            )
            .scalars()
            .all()
        )
        if not students:
            continue

        for idx_s, stu in enumerate(students):
            for day_offset in range(2):
                cat_idx = (idx_a + idx_s + day_offset) % len(DEMO_CATEGORIES)
                cat_name, cat_desc = DEMO_CATEGORIES[cat_idx]
                recorded_at = now_utc - timedelta(days=day_offset, hours=idx_s % 5)
                demo_key = f"fac:{teacher.id}:stu:{stu.id}:cls:{assign.class_id}:sec:{assign.section_id}:d:{day_offset}"
                existing_key = db.execute(
                    select(SimulatedStudentActivity.id).where(SimulatedStudentActivity.demo_key == demo_key)
                ).scalar_one_or_none()
                if existing_key is not None:
                    continue
                db.add(
                    SimulatedStudentActivity(
                        student_id=stu.id,
                        faculty_id=teacher.id,
                        class_id=assign.class_id,
                        section_id=assign.section_id,
                        subject_name=assign.subject_name,
                        session_label=f"{assign.subject_name} • Demo Session {day_offset + 1}",
                        activity_category=cat_name,
                        activity_summary=f"[SIMULATED] {cat_desc}",
                        duration_minutes=15 if cat_name == "Attentive" else 5,
                        event_count=1 if cat_name == "Attentive" else 2,
                        recorded_at=recorded_at,
                        is_simulated=True,
                        data_source="DEMO DATA — SIMULATED",
                        demo_key=demo_key,
                    )
                )
                created += 1

    db.commit()
    if created == 0:
        return SimulatedGenerateResponse(
            created_count=0,
            message="No registered students exist in your assigned sections yet. Ask HOD to register students first.",
        )
    return SimulatedGenerateResponse(
        created_count=created,
        message=f"Generated {created} simulated demonstration activity record(s).",
    )


def clear_simulated_demo_activities(db: Session, *, teacher: TeacherProfile) -> int:
    """Delete ONLY simulated demo rows for this teacher; never deletes genuine records."""
    res = db.execute(
        delete(SimulatedStudentActivity).where(
            SimulatedStudentActivity.faculty_id == teacher.id,
            SimulatedStudentActivity.is_simulated.is_(True),
        )
    )
    db.commit()
    return int(res.rowcount or 0)


def build_activity_comparison(
    db: Session,
    *,
    teacher: TeacherProfile,
    class_id: Optional[int] = None,
    section_id: Optional[int] = None,
    category: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> ActivityComparisonResponse:
    """Aggregate simulated classroom activity across students, classes/sections, and sessions."""
    rows = _query_teacher_demo_activities(
        db,
        teacher=teacher,
        class_id=class_id,
        section_id=section_id,
        category=category,
        date_from=date_from,
        date_to=date_to,
    )
    total = len(rows)
    insufficient_overall = total < 5

    cat_names = [c[0] for c in DEMO_CATEGORIES]
    cat_counts: dict[str, int] = {name: 0 for name in cat_names}
    for r in rows:
        cat_counts[r.activity_category] = cat_counts.get(r.activity_category, 0) + 1

    category_distribution = [
        CategoryCountItem(
            category=name,
            count=cat_counts.get(name, 0),
            percentage=None if insufficient_overall or total == 0 else round((cat_counts.get(name, 0) / total) * 100.0, 1),
        )
        for name in cat_names
    ]

    def _group_breakdown(key_fn, label_fn, sublabel_fn) -> list[GroupActivityBreakdown]:
        buckets: dict[str, list[SimulatedStudentActivity]] = defaultdict(list)
        labels: dict[str, str] = {}
        sublabels: dict[str, Optional[str]] = {}
        for row in rows:
            k = key_fn(row)
            buckets[k].append(row)
            labels[k] = label_fn(row)
            sublabels[k] = sublabel_fn(row)

        out: list[GroupActivityBreakdown] = []
        for k, group_rows in buckets.items():
            counts = {name: 0 for name in cat_names}
            for gr in group_rows:
                counts[gr.activity_category] = counts.get(gr.activity_category, 0) + 1
            gtot = len(group_rows)
            attentive_pct = (
                None if gtot < 3 else round((counts.get("Attentive", 0) / gtot) * 100.0, 1)
            )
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
        out.sort(key=lambda item: (-item.total_events, item.label))
        return out

    by_student = _group_breakdown(
        lambda r: str(r.student_id),
        lambda r: f"{r.student.user.full_name} ({r.student.student_code})",
        lambda r: f"{r.academic_class.code} • {r.section.name}",
    )
    by_class_section = _group_breakdown(
        lambda r: f"{r.class_id}:{r.section_id}",
        lambda r: f"{r.academic_class.name} ({r.section.name})",
        lambda r: r.academic_class.code,
    )
    by_session = _group_breakdown(
        lambda r: r.session_label,
        lambda r: r.session_label,
        lambda r: f"{r.academic_class.code} • {r.section.name}",
    )
    by_date = _group_breakdown(
        lambda r: r.recorded_at.date().isoformat(),
        lambda r: r.recorded_at.date().isoformat(),
        lambda r: f"{r.academic_class.code} • {r.section.name}",
    )
    by_date.sort(key=lambda item: item.group_key)

    return ActivityComparisonResponse(
        is_simulated_demo=True,
        notice=SIMULATED_DEMO_NOTICE,
        date_from=date_from,
        date_to=date_to,
        total_records=total,
        insufficient_data_for_percentages=insufficient_overall,
        category_distribution=category_distribution,
        by_student=by_student,
        by_class_section=by_class_section,
        by_session=by_session,
        by_date=by_date,
    )
