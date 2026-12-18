"""HOD dashboard statistics and activity aggregation service."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicClass, AcademicYear, Department, Section, Semester
from app.models.faculty import TeacherProfile
from app.models.timetable import ActivityLog, Timetable, TimetableVersion
from app.models.user import User
from app.schemas.dashboard import (
    ActivityItemOut,
    DashboardOverviewResponse,
    TimetableStatusOverview,
)


def get_dashboard_overview(db: Session, current_user: User) -> DashboardOverviewResponse:
    """Compute live HOD dashboard metrics directly from PostgreSQL."""
    dept: Department | None = None
    if current_user.department_id is not None:
        dept = db.get(Department, current_user.department_id)

    teacher_stmt = select(func.count(TeacherProfile.id)).where(TeacherProfile.is_active.is_(True))
    class_stmt = select(func.count(AcademicClass.id))
    section_stmt = select(func.count(Section.id)).join(AcademicClass, Section.class_id == AcademicClass.id)
    timetable_stmt = select(func.count(Timetable.id)).where(Timetable.status == "published")
    version_stmt = (
        select(func.count(TimetableVersion.id))
        .join(Timetable, TimetableVersion.timetable_id == Timetable.id)
        .where(Timetable.status == "published")
    )
    latest_pub_stmt = (
        select(func.max(TimetableVersion.published_at))
        .join(Timetable, TimetableVersion.timetable_id == Timetable.id)
        .where(Timetable.status == "published")
    )

    if dept is not None:
        teacher_stmt = teacher_stmt.where(TeacherProfile.department_id == dept.id)
        class_stmt = class_stmt.where(AcademicClass.department_id == dept.id)
        section_stmt = section_stmt.where(AcademicClass.department_id == dept.id)
        timetable_stmt = timetable_stmt.where(Timetable.department_id == dept.id)
        version_stmt = version_stmt.where(Timetable.department_id == dept.id)
        latest_pub_stmt = latest_pub_stmt.where(Timetable.department_id == dept.id)

    total_teachers = db.execute(teacher_stmt).scalar_one() or 0
    total_classes = db.execute(class_stmt).scalar_one() or 0
    total_sections = db.execute(section_stmt).scalar_one() or 0
    published_timetables = db.execute(timetable_stmt).scalar_one() or 0
    total_versions_published = db.execute(version_stmt).scalar_one() or 0
    latest_published_at = db.execute(latest_pub_stmt).scalar_one()

    current_year = (
        db.execute(select(AcademicYear).order_by(AcademicYear.is_current.desc(), AcademicYear.id.desc()))
        .scalars()
        .first()
    )
    current_semester = None
    if current_year:
        current_semester = (
            db.execute(
                select(Semester)
                .where(Semester.academic_year_id == current_year.id)
                .order_by(Semester.is_current.desc(), Semester.term_number.asc())
            )
            .scalars()
            .first()
        )

    if total_sections == 0:
        status_label = "No sections configured"
    elif published_timetables == 0:
        status_label = "Pending initial publication"
    elif published_timetables < total_sections:
        status_label = f"{published_timetables} of {total_sections} sections published"
    else:
        status_label = "All sections published"

    activities = (
        db.execute(
            select(ActivityLog)
            .options(joinedload(ActivityLog.actor))
            .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
            .limit(10)
        )
        .scalars()
        .all()
    )

    return DashboardOverviewResponse(
        hod_name=current_user.full_name,
        department_name=dept.name if dept else "All Departments",
        department_code=dept.code if dept else "ALL",
        current_academic_year=current_year.label if current_year else "Not configured",
        current_semester=current_semester.name if current_semester else "Not configured",
        total_teachers=total_teachers,
        total_classes=total_classes,
        total_sections=total_sections,
        timetable_status=TimetableStatusOverview(
            published_timetables=published_timetables,
            total_class_sections=total_sections,
            total_versions_published=total_versions_published,
            latest_published_at=latest_published_at,
            status_label=status_label,
        ),
        recent_activity=[
            ActivityItemOut(
                id=item.id,
                action=item.action,
                entity_type=item.entity_type,
                entity_id=item.entity_id,
                summary=item.summary,
                actor_name=item.actor.full_name if item.actor else None,
                created_at=item.created_at,
            )
            for item in activities
        ],
    )
