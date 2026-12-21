"""Faculty management, provisioning, and assignment services."""

import re
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password
from app.models.academic import Department
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.faculty_features import ClassLogNote, SimulatedStudentActivity
from app.models.notifications_sos import SosIncident
from app.models.timetable import TimetableEntry, TimetableRecipient
from app.models.user import User, UserRole
from app.schemas.faculty import (
    EnableFacultyLoginResponse,
    FacultyAssignmentsUpdateRequest,
    FacultyCreateRequest,
    FacultyListResponse,
    FacultyUpdateRequest,
    TeacherAssignmentInput,
    TeacherAssignmentOut,
    TeacherOut,
)
from app.services.academic_service import validate_academic_scope
from app.services.activity_service import record_activity

PHONE_PATTERN = re.compile(r"^[0-9+\-\s().]+$")


def _normalize_phone(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not PHONE_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number may only contain digits, spaces, +, -, and parentheses.",
        )
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 7 or len(digits) > 15:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number must contain between 7 and 15 digits.",
        )
    return cleaned


def _validate_required_text(value: str, label: str, min_len: int = 2) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{label} must be at least {min_len} characters.",
        )
    return cleaned


def _ensure_hod_department_scope(actor_user: User, department_id: int) -> None:
    if actor_user.department_id is not None and actor_user.department_id != department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage faculty within your assigned department.",
        )


def _attendance_counts_map(db: Session, teacher_ids: list[int]) -> dict[int, int]:
    if not teacher_ids:
        return {}
    rows = db.execute(
        select(AttendanceSession.faculty_id, func.count(AttendanceSession.id))
        .where(AttendanceSession.faculty_id.in_(teacher_ids))
        .group_by(AttendanceSession.faculty_id)
    ).all()
    return {int(row[0]): int(row[1]) for row in rows}


def _serialize_teacher(teacher: TeacherProfile, attendance_sessions_count: int = 0) -> TeacherOut:
    assignment_items = [
        TeacherAssignmentOut(
            id=a.id,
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
        )
        for a in sorted(
            teacher.assignments,
            key=lambda item: (item.academic_class.year_level, item.section.name, item.subject_name),
        )
    ]

    return TeacherOut(
        id=teacher.id,
        teacher_code=teacher.teacher_code,
        full_name=teacher.full_name,
        email=teacher.email,
        phone_number=teacher.phone_number,
        department_id=teacher.department_id,
        department_name=teacher.department.name,
        department_code=teacher.department.code,
        designation=teacher.designation,
        specialization=teacher.specialization,
        is_active=teacher.is_active,
        has_portal_account=teacher.user_id is not None,
        created_at=teacher.created_at,
        attendance_sessions_count=attendance_sessions_count,
        assignments=assignment_items,
    )


def _load_teacher_full(db: Session, teacher_id: int) -> TeacherProfile:
    teacher = (
        db.execute(
            select(TeacherProfile)
            .options(
                joinedload(TeacherProfile.department),
                joinedload(TeacherProfile.user),
                joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.academic_year),
                joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.semester),
                joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.academic_class),
                joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.section),
            )
            .where(TeacherProfile.id == teacher_id)
            .execution_options(populate_existing=True)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Faculty profile not found.",
        )
    return teacher


def _validate_and_build_assignments(
    db: Session,
    *,
    department_id: int,
    items: list[TeacherAssignmentInput],
) -> list[dict]:
    seen_keys: set[tuple[int, int, int, int, str]] = set()
    validated_rows: list[dict] = []

    for item in items:
        subj_name = _validate_required_text(item.subject_name, "Subject name", min_len=1)
        subj_code = item.subject_code.strip().upper() if item.subject_code and item.subject_code.strip() else None

        _yr, resolved_sem, _dept, _cls, _sec = validate_academic_scope(
            db,
            academic_year_id=item.academic_year_id,
            semester_id=item.semester_id,
            department_id=department_id,
            class_id=item.class_id,
            section_id=item.section_id,
        )

        dedupe_key = (
            item.academic_year_id,
            resolved_sem.id,
            item.class_id,
            item.section_id,
            subj_name.lower(),
        )
        if dedupe_key in seen_keys:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate assignment for '{subj_name}' in the same class and section.",
            )
        seen_keys.add(dedupe_key)

        validated_rows.append(
            {
                "academic_year_id": item.academic_year_id,
                "semester_id": resolved_sem.id,
                "class_id": item.class_id,
                "section_id": item.section_id,
                "subject_name": subj_name,
                "subject_code": subj_code,
            }
        )

    return validated_rows


def list_faculty(
    db: Session,
    *,
    department_id: Optional[int] = None,
    search: Optional[str] = None,
    class_id: Optional[int] = None,
    section_id: Optional[int] = None,
    include_inactive: bool = False,
) -> FacultyListResponse:
    """Retrieve faculty profiles with department and class/section assignments."""
    stmt = (
        select(TeacherProfile)
        .options(
            joinedload(TeacherProfile.department),
            joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.academic_year),
            joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.semester),
            joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.academic_class),
            joinedload(TeacherProfile.assignments).joinedload(TeacherAssignment.section),
        )
        .order_by(TeacherProfile.is_active.desc(), TeacherProfile.full_name.asc())
    )

    if not include_inactive:
        stmt = stmt.where(TeacherProfile.is_active.is_(True))

    if department_id is not None:
        stmt = stmt.where(TeacherProfile.department_id == department_id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                TeacherProfile.full_name.ilike(pattern),
                TeacherProfile.teacher_code.ilike(pattern),
                TeacherProfile.email.ilike(pattern),
                TeacherProfile.phone_number.ilike(pattern),
                TeacherProfile.designation.ilike(pattern),
                TeacherProfile.specialization.ilike(pattern),
            )
        )

    teachers = list(db.execute(stmt).unique().scalars().all())
    count_map = _attendance_counts_map(db, [t.id for t in teachers])

    results: list[TeacherOut] = []
    for teacher in teachers:
        filtered_assignments = teacher.assignments
        if class_id is not None:
            filtered_assignments = [a for a in filtered_assignments if a.class_id == class_id]
        if section_id is not None:
            filtered_assignments = [a for a in filtered_assignments if a.section_id == section_id]

        if (class_id is not None or section_id is not None) and not filtered_assignments:
            continue

        results.append(_serialize_teacher(teacher, count_map.get(teacher.id, 0)))

    return FacultyListResponse(items=results, total=len(results))


def get_faculty_detail(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
) -> TeacherOut:
    """Return full details for a single faculty member in the HOD's scope."""
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)
    count_map = _attendance_counts_map(db, [teacher.id])
    return _serialize_teacher(teacher, count_map.get(teacher.id, 0))


def create_faculty(
    db: Session,
    *,
    actor_user: User,
    payload: FacultyCreateRequest,
) -> TeacherOut:
    """Create a TeacherProfile, linked TEACHER login account, and initial class assignments."""
    department = db.get(Department, payload.department_id)
    if not department:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected department was not found.",
        )
    _ensure_hod_department_scope(actor_user, department.id)

    full_name = _validate_required_text(payload.full_name, "Full name", min_len=2)
    teacher_code = _validate_required_text(payload.teacher_code, "Faculty ID", min_len=2).upper()
    designation = _validate_required_text(payload.designation, "Designation", min_len=2)
    norm_email = str(payload.email).strip().lower()
    phone_number = _normalize_phone(payload.phone_number)
    specialization = (
        payload.specialization.strip()
        if payload.specialization and payload.specialization.strip()
        else None
    )

    if len(payload.password.strip()) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Initial password must be at least 8 characters long.",
        )

    existing_code = db.execute(
        select(TeacherProfile.id).where(func.upper(TeacherProfile.teacher_code) == teacher_code)
    ).scalar_one_or_none()
    if existing_code is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A faculty member with Faculty ID '{teacher_code}' already exists.",
        )

    existing_teacher_email = db.execute(
        select(TeacherProfile.id).where(func.lower(TeacherProfile.email) == norm_email)
    ).scalar_one_or_none()
    existing_user_email = db.execute(
        select(User.id).where(func.lower(User.email) == norm_email)
    ).scalar_one_or_none()
    if existing_teacher_email is not None or existing_user_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An account with email '{norm_email}' already exists.",
        )

    validated_assignments = _validate_and_build_assignments(
        db,
        department_id=department.id,
        items=payload.assignments,
    )

    user = User(
        email=norm_email,
        full_name=full_name,
        password_hash=hash_password(payload.password),
        role=UserRole.TEACHER,
        department_id=department.id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()

    teacher = TeacherProfile(
        user_id=user.id,
        teacher_code=teacher_code,
        full_name=full_name,
        email=norm_email,
        phone_number=phone_number,
        department_id=department.id,
        designation=designation,
        specialization=specialization,
        is_active=payload.is_active,
    )
    db.add(teacher)
    db.flush()

    for row in validated_assignments:
        db.add(TeacherAssignment(teacher_id=teacher.id, **row))

    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_created",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=(
            f"Added faculty member {teacher.full_name} ({teacher.teacher_code}) "
            f"to {department.code} with {len(validated_assignments)} class assignment(s)."
        ),
    )
    db.commit()

    created = _load_teacher_full(db, teacher.id)
    return _serialize_teacher(created, 0)


def update_faculty(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
    payload: FacultyUpdateRequest,
) -> TeacherOut:
    """Update faculty metadata and keep any linked Teacher user account synchronized."""
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)

    fields_set = payload.model_fields_set

    if "department_id" in fields_set and payload.department_id is not None:
        department = db.get(Department, payload.department_id)
        if not department:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected department was not found.",
            )
        _ensure_hod_department_scope(actor_user, department.id)
        teacher.department_id = department.id
        if teacher.user is not None:
            teacher.user.department_id = department.id

    if "teacher_code" in fields_set and payload.teacher_code is not None:
        new_code = _validate_required_text(payload.teacher_code, "Faculty ID", min_len=2).upper()
        if new_code != teacher.teacher_code.upper():
            dup_code = db.execute(
                select(TeacherProfile.id).where(
                    func.upper(TeacherProfile.teacher_code) == new_code,
                    TeacherProfile.id != teacher.id,
                )
            ).scalar_one_or_none()
            if dup_code is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"A faculty member with Faculty ID '{new_code}' already exists.",
                )
        teacher.teacher_code = new_code

    if "email" in fields_set and payload.email is not None:
        new_email = str(payload.email).strip().lower()
        if new_email != teacher.email.lower():
            dup_teacher = db.execute(
                select(TeacherProfile.id).where(
                    func.lower(TeacherProfile.email) == new_email,
                    TeacherProfile.id != teacher.id,
                )
            ).scalar_one_or_none()
            user_stmt = select(User.id).where(func.lower(User.email) == new_email)
            if teacher.user_id is not None:
                user_stmt = user_stmt.where(User.id != teacher.user_id)
            dup_user = db.execute(user_stmt).scalar_one_or_none()
            if dup_teacher is not None or dup_user is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"An account with email '{new_email}' already exists.",
                )
        teacher.email = new_email
        if teacher.user is not None:
            teacher.user.email = new_email

    if "full_name" in fields_set and payload.full_name is not None:
        cleaned_name = _validate_required_text(payload.full_name, "Full name", min_len=2)
        teacher.full_name = cleaned_name
        if teacher.user is not None:
            teacher.user.full_name = cleaned_name

    if "phone_number" in fields_set:
        teacher.phone_number = _normalize_phone(payload.phone_number)

    if "designation" in fields_set and payload.designation is not None:
        teacher.designation = _validate_required_text(payload.designation, "Designation", min_len=2)

    if "specialization" in fields_set:
        teacher.specialization = (
            payload.specialization.strip()
            if payload.specialization and payload.specialization.strip()
            else None
        )

    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_updated",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=f"Updated faculty profile details for {teacher.full_name} ({teacher.teacher_code}).",
    )
    db.commit()

    refreshed = _load_teacher_full(db, teacher.id)
    count_map = _attendance_counts_map(db, [refreshed.id])
    return _serialize_teacher(refreshed, count_map.get(refreshed.id, 0))


def update_faculty_assignments(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
    payload: FacultyAssignmentsUpdateRequest,
) -> TeacherOut:
    """Replace and validate HOD class/section/subject assignments for a faculty member."""
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)

    validated_rows = _validate_and_build_assignments(
        db,
        department_id=teacher.department_id,
        items=payload.assignments,
    )

    for existing in list(teacher.assignments):
        db.delete(existing)
    db.flush()

    for row in validated_rows:
        db.add(TeacherAssignment(teacher_id=teacher.id, **row))

    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_assignments_updated",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=(
            f"Updated class/subject assignments for {teacher.full_name} "
            f"({len(validated_rows)} active assignment(s))."
        ),
    )
    db.commit()

    refreshed = _load_teacher_full(db, teacher.id)
    count_map = _attendance_counts_map(db, [refreshed.id])
    return _serialize_teacher(refreshed, count_map.get(refreshed.id, 0))


def add_faculty_assignment(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
    item: TeacherAssignmentInput,
) -> TeacherOut:
    """Add a single class/section/subject assignment to a faculty member, preventing duplicates."""
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)

    validated = _validate_and_build_assignments(
        db,
        department_id=teacher.department_id,
        items=[item],
    )[0]

    duplicate = any(
        a.academic_year_id == validated["academic_year_id"]
        and a.semester_id == validated["semester_id"]
        and a.class_id == validated["class_id"]
        and a.section_id == validated["section_id"]
        and a.subject_name.strip().lower() == validated["subject_name"].lower()
        for a in teacher.assignments
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{teacher.full_name} is already assigned '{validated['subject_name']}' in that class and section.",
        )

    db.add(TeacherAssignment(teacher_id=teacher.id, **validated))
    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_assignment_added",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=f"Assigned '{validated['subject_name']}' to {teacher.full_name} ({teacher.teacher_code}).",
    )
    db.commit()

    refreshed = _load_teacher_full(db, teacher.id)
    count_map = _attendance_counts_map(db, [refreshed.id])
    return _serialize_teacher(refreshed, count_map.get(refreshed.id, 0))


def remove_faculty_assignment(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
    assignment_id: int,
) -> TeacherOut:
    """Remove a single class/section/subject assignment without deleting the faculty profile."""
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)

    target = next((a for a in teacher.assignments if a.id == assignment_id), None)
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Faculty assignment not found.",
        )

    subj_label = f"{target.subject_name} ({target.academic_class.code} {target.section.name})"
    db.delete(target)
    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_assignment_removed",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=f"Removed assignment {subj_label} from {teacher.full_name} ({teacher.teacher_code}).",
    )
    db.commit()

    refreshed = _load_teacher_full(db, teacher.id)
    count_map = _attendance_counts_map(db, [refreshed.id])
    return _serialize_teacher(refreshed, count_map.get(refreshed.id, 0))


def update_faculty_status(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
    is_active: bool,
) -> TeacherOut:
    """Activate or deactivate a faculty profile and any linked user login account."""
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)

    teacher.is_active = is_active
    if teacher.user is not None:
        teacher.user.is_active = is_active

    action = "faculty_activated" if is_active else "faculty_deactivated"
    verb = "Activated" if is_active else "Deactivated"
    record_activity(
        db,
        actor_id=actor_user.id,
        action=action,
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=f"{verb} faculty account for {teacher.full_name} ({teacher.teacher_code}).",
    )
    db.commit()

    refreshed = _load_teacher_full(db, teacher.id)
    count_map = _attendance_counts_map(db, [refreshed.id])
    return _serialize_teacher(refreshed, count_map.get(refreshed.id, 0))


def delete_faculty(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
) -> dict[str, str]:
    """
    Remove a faculty profile only if no historical attendance or academic records exist.
    Faculty with historical attendance records must be deactivated instead.
    """
    teacher = _load_teacher_full(db, teacher_id)
    _ensure_hod_department_scope(actor_user, teacher.department_id)

    attendance_sessions = (
        db.execute(
            select(func.count(AttendanceSession.id)).where(AttendanceSession.faculty_id == teacher.id)
        ).scalar_one()
        or 0
    )
    attendance_records = (
        db.execute(
            select(func.count(AttendanceRecord.id)).where(AttendanceRecord.faculty_id == teacher.id)
        ).scalar_one()
        or 0
    )
    if attendance_sessions > 0 or attendance_records > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cannot permanently delete faculty with historical attendance records. "
                "Deactivate the faculty account instead."
            ),
        )

    has_timetable_links = (
        (
            db.execute(
                select(func.count(TimetableEntry.id)).where(TimetableEntry.teacher_id == teacher.id)
            ).scalar_one()
            or 0
        )
        > 0
        or (
            db.execute(
                select(func.count(TimetableRecipient.id)).where(TimetableRecipient.teacher_id == teacher.id)
            ).scalar_one()
            or 0
        )
        > 0
        or (
            db.execute(
                select(func.count(ClassLogNote.id)).where(ClassLogNote.faculty_id == teacher.id)
            ).scalar_one()
            or 0
        )
        > 0
        or (
            db.execute(
                select(func.count(SimulatedStudentActivity.id)).where(
                    SimulatedStudentActivity.faculty_id == teacher.id
                )
            ).scalar_one()
            or 0
        )
        > 0
        or (
            db.execute(
                select(func.count(SosIncident.id)).where(
                    or_(
                        SosIncident.faculty_id == teacher.id,
                        SosIncident.assigned_faculty_id == teacher.id,
                    )
                )
            ).scalar_one()
            or 0
        )
        > 0
    )
    if has_timetable_links:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cannot permanently delete faculty linked to published timetables, class logs, or SOS history. "
                "Deactivate the faculty account instead."
            ),
        )

    linked_user = teacher.user if teacher.user and teacher.user.role == UserRole.TEACHER else None
    label = f"{teacher.full_name} ({teacher.teacher_code})"
    db.delete(teacher)
    db.flush()
    if linked_user is not None:
        db.delete(linked_user)

    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_deleted",
        entity_type="teacher_profile",
        entity_id=teacher_id,
        summary=f"Deleted unreferenced faculty profile {label}.",
    )
    db.commit()
    return {"message": f"Deleted faculty profile {label}."}


def enable_faculty_portal_login(
    db: Session,
    *,
    actor_user: User,
    teacher_id: int,
    password: str,
) -> EnableFacultyLoginResponse:
    """Create and link a TEACHER User login account to an existing TeacherProfile (HOD only)."""
    teacher = db.execute(
        select(TeacherProfile).where(TeacherProfile.id == teacher_id)
    ).scalar_one_or_none()
    if not teacher or not teacher.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active faculty profile not found.",
        )
    if actor_user.department_id is not None and actor_user.department_id != teacher.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only provision accounts for faculty in your assigned department.",
        )
    if teacher.user_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{teacher.full_name} already has an active Faculty portal account.",
        )

    norm_email = teacher.email.strip().lower()
    existing_email = db.execute(select(User).where(User.email == norm_email)).scalar_one_or_none()
    if existing_email:
        if existing_email.role == UserRole.TEACHER:
            existing_link = db.execute(
                select(TeacherProfile).where(TeacherProfile.user_id == existing_email.id)
            ).scalar_one_or_none()
            if existing_link is None:
                teacher.user_id = existing_email.id
                existing_email.password_hash = hash_password(password)
                db.commit()
                return EnableFacultyLoginResponse(
                    teacher_id=teacher.id,
                    user_id=existing_email.id,
                    email=existing_email.email,
                    full_name=teacher.full_name,
                    message=f"Linked existing teacher user account for {teacher.full_name}.",
                )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An account with email '{norm_email}' already exists.",
        )

    user = User(
        email=norm_email,
        full_name=teacher.full_name,
        password_hash=hash_password(password),
        role=UserRole.TEACHER,
        department_id=teacher.department_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    teacher.user_id = user.id

    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_portal_enabled",
        entity_type="teacher_profile",
        entity_id=teacher.id,
        summary=f"Enabled Faculty portal login for {teacher.full_name} ({teacher.teacher_code}).",
    )
    db.commit()
    return EnableFacultyLoginResponse(
        teacher_id=teacher.id,
        user_id=user.id,
        email=user.email,
        full_name=teacher.full_name,
        message=f"Faculty portal login enabled for {teacher.full_name} ({user.email}).",
    )
