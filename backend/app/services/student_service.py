"""Student account provisioning, consent governance, and reference face enrollment services."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.security import hash_password
from app.ml.face_pipeline import extract_single_face_embedding
from app.models.academic import AcademicClass, AcademicYear, Department, Section
from app.models.attendance import AttendanceRecord
from app.models.faculty_features import SimulatedStudentActivity
from app.models.notifications_sos import EmergencyContact, Notification, SosIncident
from app.models.student import StudentProfile
from app.models.timetable import ActivityLog
from app.models.user import RevokedToken, User, UserRole
from app.schemas.student import (
    FaceEnrollmentResponse,
    FaceQualityMetricsOut,
    StudentBulkImportRequest,
    StudentCreateRequest,
    StudentDeleteResponse,
    StudentListResponse,
    StudentManagementActionResponse,
    StudentProfileOut,
    StudentReassignRequest,
    StudentUpdateRequest,
)
from app.services.activity_service import record_activity

ALLOWED_FACE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def _attendance_record_counts_map(db: Session, student_ids: list[int]) -> dict[int, int]:
    if not student_ids:
        return {}
    rows = db.execute(
        select(AttendanceRecord.student_id, func.count(AttendanceRecord.id))
        .where(AttendanceRecord.student_id.in_(student_ids))
        .group_by(AttendanceRecord.student_id)
    ).all()
    return {int(row[0]): int(row[1]) for row in rows}


def _serialize_student(student: StudentProfile, attendance_records_count: int = 0) -> StudentProfileOut:
    return StudentProfileOut(
        id=student.id,
        user_id=student.user_id,
        student_code=student.student_code,
        full_name=student.user.full_name,
        email=student.user.email,
        department_id=student.department_id,
        department_name=student.department.name,
        department_code=student.department.code,
        academic_year_id=student.academic_year_id,
        academic_year_label=student.academic_year.label,
        class_id=student.class_id,
        class_name=student.academic_class.name if student.academic_class else None,
        class_code=student.academic_class.code if student.academic_class else None,
        section_id=student.section_id,
        section_name=student.section.name if student.section else None,
        batch=student.batch,
        biometric_consent=student.biometric_consent,
        consent_granted_at=student.consent_granted_at,
        consent_withdrawn_at=student.consent_withdrawn_at,
        manual_attendance_only=student.manual_attendance_only,
        face_enrollment_status=student.face_enrollment_status,
        face_enrolled_at=student.face_enrolled_at,
        preprocessing_version=student.preprocessing_version,
        is_active=student.is_active and student.user.is_active,
        attendance_records_count=attendance_records_count,
        created_at=student.created_at,
    )


def _load_student_full(db: Session, student_id: int) -> StudentProfile:
    row = (
        db.execute(
            select(StudentProfile)
            .options(
                joinedload(StudentProfile.user),
                joinedload(StudentProfile.department),
                joinedload(StudentProfile.academic_year),
                joinedload(StudentProfile.academic_class),
                joinedload(StudentProfile.section),
            )
            .where(StudentProfile.id == student_id)
        )
        .scalar_one_or_none()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    return row


def _validate_student_scope(db: Session, payload: StudentCreateRequest, actor_user: User) -> None:
    if actor_user.department_id is not None and actor_user.department_id != payload.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only register students within your assigned department.",
        )

    if not db.get(AcademicYear, payload.academic_year_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selected academic year does not exist.")
    if not db.get(Department, payload.department_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selected department does not exist.")

    cls_obj = db.get(AcademicClass, payload.class_id)
    if not cls_obj or cls_obj.department_id != payload.department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected class does not belong to the selected department.",
        )

    sec_obj = db.get(Section, payload.section_id)
    if not sec_obj or sec_obj.class_id != payload.class_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected section does not belong to the selected class.",
        )


def _insert_student_row(db: Session, *, actor_user: User, payload: StudentCreateRequest) -> StudentProfile:
    _validate_student_scope(db, payload, actor_user)

    norm_email = payload.email.strip().lower()
    norm_code = payload.student_code.strip().upper()
    norm_batch = payload.batch.strip().upper() if payload.batch and payload.batch.strip() else None

    if db.execute(select(User.id).where(User.email == norm_email)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An account with email '{norm_email}' already exists.",
        )
    if db.execute(select(StudentProfile.id).where(StudentProfile.student_code == norm_code)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A student with ID '{norm_code}' already exists.",
        )

    user = User(
        email=norm_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.STUDENT,
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    student = StudentProfile(
        user_id=user.id,
        student_code=norm_code,
        batch=norm_batch,
        department_id=payload.department_id,
        academic_year_id=payload.academic_year_id,
        class_id=payload.class_id,
        section_id=payload.section_id,
        manual_attendance_only=payload.manual_attendance_only,
        face_enrollment_status="not_enrolled",
        is_active=True,
    )
    db.add(student)
    db.flush()
    return student


def create_student_account(db: Session, *, actor_user: User, payload: StudentCreateRequest) -> StudentProfileOut:
    """Create a single student login + academic profile in a transaction."""
    try:
        student = _insert_student_row(db, actor_user=actor_user, payload=payload)
        record_activity(
            db,
            actor_id=actor_user.id,
            action="student_registered",
            entity_type="student_profile",
            entity_id=student.id,
            summary=f"Registered student {payload.full_name.strip()} ({student.student_code}).",
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    return _serialize_student(_load_student_full(db, student.id))


def bulk_import_students(db: Session, *, actor_user: User, payload: StudentBulkImportRequest) -> StudentListResponse:
    """Atomically import a batch of students without creating duplicate accounts or sections."""
    created_ids: list[int] = []
    try:
        for item in payload.students:
            st = _insert_student_row(db, actor_user=actor_user, payload=item)
            created_ids.append(st.id)

        record_activity(
            db,
            actor_id=actor_user.id,
            action="students_bulk_imported",
            entity_type="student_profile",
            entity_id=None,
            summary=f"Bulk imported {len(created_ids)} student account(s).",
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    items = [_serialize_student(_load_student_full(db, sid)) for sid in created_ids]
    return StudentListResponse(items=items, total=len(items))


def list_students(
    db: Session,
    *,
    department_id: Optional[int] = None,
    class_id: Optional[int] = None,
    section_id: Optional[int] = None,
    search: Optional[str] = None,
) -> StudentListResponse:
    """List students scoped to department/class/section."""
    stmt = (
        select(StudentProfile)
        .join(StudentProfile.user)
        .options(
            joinedload(StudentProfile.user),
            joinedload(StudentProfile.department),
            joinedload(StudentProfile.academic_year),
            joinedload(StudentProfile.academic_class),
            joinedload(StudentProfile.section),
        )
        .order_by(StudentProfile.student_code.asc())
    )
    if department_id is not None:
        stmt = stmt.where(StudentProfile.department_id == department_id)
    if class_id is not None:
        stmt = stmt.where(StudentProfile.class_id == class_id)
    if section_id is not None:
        stmt = stmt.where(StudentProfile.section_id == section_id)
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                StudentProfile.student_code.ilike(pat),
                User.full_name.ilike(pat),
                User.email.ilike(pat),
            )
        )

    rows = list(db.execute(stmt).scalars().unique().all())
    counts_map = _attendance_record_counts_map(db, [r.id for r in rows])
    items = [_serialize_student(r, counts_map.get(r.id, 0)) for r in rows]
    return StudentListResponse(items=items, total=len(items))


def _ensure_student_hod_scope(actor_user: User, student: StudentProfile) -> None:
    if actor_user.department_id is not None and actor_user.department_id != student.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only manage students within your assigned department.",
        )


def get_student_detail(db: Session, *, actor_user: User, student_id: int) -> StudentProfileOut:
    student = _load_student_full(db, student_id)
    _ensure_student_hod_scope(actor_user, student)
    counts = _attendance_record_counts_map(db, [student.id])
    return _serialize_student(student, counts.get(student.id, 0))


def update_student_profile(
    db: Session,
    *,
    actor_user: User,
    student_id: int,
    payload: StudentUpdateRequest,
) -> StudentManagementActionResponse:
    """Update a student's editable identity details without altering enrollment or attendance history."""
    student = _load_student_full(db, student_id)
    _ensure_student_hod_scope(actor_user, student)

    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Full name must be at least 2 characters.",
            )
        student.user.full_name = cleaned_name

    if payload.student_code is not None:
        norm_code = payload.student_code.strip().upper()
        if len(norm_code) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Student ID must be at least 2 characters.",
            )
        dup_code = db.execute(
            select(StudentProfile.id).where(
                func.upper(StudentProfile.student_code) == norm_code,
                StudentProfile.id != student.id,
            )
        ).scalar_one_or_none()
        if dup_code is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Student ID '{norm_code}' is already assigned to another student.",
            )
        student.student_code = norm_code

    if payload.email is not None:
        norm_email = payload.email.strip().lower()
        if "@" not in norm_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter a valid email address.",
            )
        dup_email = db.execute(
            select(User.id).where(
                func.lower(User.email) == norm_email,
                User.id != student.user_id,
            )
        ).scalar_one_or_none()
        if dup_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{norm_email}' is already registered to another account.",
            )
        student.user.email = norm_email

    if payload.batch is not None:
        student.batch = payload.batch.strip().upper() if payload.batch.strip() else None

    if payload.manual_attendance_only is not None:
        student.manual_attendance_only = payload.manual_attendance_only

    record_activity(
        db,
        actor_id=actor_user.id,
        action="student_updated",
        entity_type="student_profile",
        entity_id=student.id,
        summary=f"Updated profile details for {student.user.full_name} ({student.student_code}).",
    )
    db.commit()

    refreshed = _load_student_full(db, student.id)
    counts = _attendance_record_counts_map(db, [refreshed.id])
    return StudentManagementActionResponse(
        message=f"Updated profile details for {refreshed.user.full_name} ({refreshed.student_code}).",
        student=_serialize_student(refreshed, counts.get(refreshed.id, 0)),
    )


def remove_student_from_class(
    db: Session,
    *,
    actor_user: User,
    student_id: int,
) -> StudentManagementActionResponse:
    """
    Remove a student's active class/section enrollment without deleting the student account,
    face enrollment data, or historical attendance records.
    """
    student = _load_student_full(db, student_id)
    _ensure_student_hod_scope(actor_user, student)

    if student.class_id is None and student.section_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student is not currently enrolled in any class or section.",
        )

    old_class = student.academic_class.name if student.academic_class else "Class"
    old_sec = student.section.name if student.section else "Section"

    student.class_id = None
    student.section_id = None
    student.batch = None

    record_activity(
        db,
        actor_id=actor_user.id,
        action="student_class_removed",
        entity_type="student_profile",
        entity_id=student.id,
        summary=(
            f"Removed {student.user.full_name} ({student.student_code}) from "
            f"{old_class} ({old_sec}); account and historical attendance preserved."
        ),
    )
    db.commit()

    refreshed = _load_student_full(db, student.id)
    counts = _attendance_record_counts_map(db, [refreshed.id])
    return StudentManagementActionResponse(
        message=(
            f"Removed {refreshed.user.full_name} ({refreshed.student_code}) from "
            f"{old_class} — {old_sec}. Student account and attendance history preserved."
        ),
        student=_serialize_student(refreshed, counts.get(refreshed.id, 0)),
    )


def reassign_student_section(
    db: Session,
    *,
    actor_user: User,
    student_id: int,
    payload: StudentReassignRequest,
) -> StudentManagementActionResponse:
    """Assign or transfer an existing student to another class/section within their department."""
    student = _load_student_full(db, student_id)
    _ensure_student_hod_scope(actor_user, student)

    target_year_id = payload.academic_year_id or student.academic_year_id
    if not db.get(AcademicYear, target_year_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected academic year does not exist.",
        )

    cls_obj = db.get(AcademicClass, payload.class_id)
    if not cls_obj or cls_obj.department_id != student.department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected class does not belong to the student's department.",
        )

    sec_obj = db.get(Section, payload.section_id)
    if not sec_obj or sec_obj.class_id != payload.class_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected section does not belong to the selected class.",
        )

    student.academic_year_id = target_year_id
    student.class_id = payload.class_id
    student.section_id = payload.section_id
    student.batch = payload.batch.strip().upper() if payload.batch and payload.batch.strip() else None

    record_activity(
        db,
        actor_id=actor_user.id,
        action="student_reassigned",
        entity_type="student_profile",
        entity_id=student.id,
        summary=(
            f"Assigned {student.user.full_name} ({student.student_code}) to "
            f"{cls_obj.name} ({sec_obj.name})."
        ),
    )
    db.commit()

    refreshed = _load_student_full(db, student.id)
    counts = _attendance_record_counts_map(db, [refreshed.id])
    return StudentManagementActionResponse(
        message=f"Assigned {refreshed.user.full_name} ({refreshed.student_code}) to {cls_obj.name} — {sec_obj.name}.",
        student=_serialize_student(refreshed, counts.get(refreshed.id, 0)),
    )


def update_student_account_status(
    db: Session,
    *,
    actor_user: User,
    student_id: int,
    is_active: bool,
) -> StudentManagementActionResponse:
    """
    Activate or deactivate a student account without permanently deleting historical attendance
    or biometric retention records. Revokes portal access immediately when deactivated.
    """
    student = _load_student_full(db, student_id)
    _ensure_student_hod_scope(actor_user, student)

    student.is_active = is_active
    student.user.is_active = is_active

    action = "student_activated" if is_active else "student_deactivated"
    verb = "Activated" if is_active else "Deactivated"
    record_activity(
        db,
        actor_id=actor_user.id,
        action=action,
        entity_type="student_profile",
        entity_id=student.id,
        summary=f"{verb} student account for {student.user.full_name} ({student.student_code}).",
    )
    db.commit()

    refreshed = _load_student_full(db, student.id)
    counts = _attendance_record_counts_map(db, [refreshed.id])
    return StudentManagementActionResponse(
        message=f"{verb} account for {refreshed.user.full_name} ({refreshed.student_code}).",
        student=_serialize_student(refreshed, counts.get(refreshed.id, 0)),
    )


def permanently_delete_student(
    db: Session,
    *,
    actor_user: User,
    student_id: int,
) -> StudentDeleteResponse:
    """
    Transactionally delete a student's profile, login account, biometric files/embeddings,
    and student-specific personal records while anonymizing retained historical attendance entries.
    """
    student = _load_student_full(db, student_id)
    _ensure_student_hod_scope(actor_user, student)

    user_obj = student.user
    if not user_obj or user_obj.role != UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target record is not a deletable student account.",
        )

    deleted_name = user_obj.full_name
    deleted_code = student.student_code

    files_to_unlink: list[str] = []
    if student.reference_image_path:
        files_to_unlink.append(student.reference_image_path)

    att_records = list(
        db.execute(select(AttendanceRecord).where(AttendanceRecord.student_id == student.id))
        .scalars()
        .all()
    )
    for rec in att_records:
        if rec.selfie_image_path:
            files_to_unlink.append(rec.selfie_image_path)

    anonymized_count = len(att_records)

    try:
        # 1. Anonymize retained historical attendance records and scrub biometric data
        for rec in att_records:
            rec.student_id = None
            rec.selfie_image_path = None
            rec.selfie_embedding = None
            rec.selfie_preprocessing_version = None
            rec.correction_reason = None
            rec.decision_notes = (
                "Archived retention record (student permanently deleted; identity anonymized)."
            )

        db.execute(
            update(AttendanceRecord)
            .where(AttendanceRecord.reviewed_by_user_id == user_obj.id)
            .values(reviewed_by_user_id=None)
        )

        # 2. Delete student-specific activity, notifications, SOS incidents, and tokens
        db.execute(
            delete(SimulatedStudentActivity).where(SimulatedStudentActivity.student_id == student.id)
        )
        db.execute(
            update(SosIncident)
            .where(SosIncident.acknowledged_by_user_id == user_obj.id)
            .values(acknowledged_by_user_id=None)
        )
        db.execute(
            update(SosIncident)
            .where(SosIncident.resolved_by_user_id == user_obj.id)
            .values(resolved_by_user_id=None)
        )
        db.execute(
            delete(Notification).where(
                or_(
                    Notification.recipient_user_id == user_obj.id,
                    Notification.sender_user_id == user_obj.id,
                )
            )
        )
        db.execute(
            delete(SosIncident).where(
                or_(
                    SosIncident.student_id == student.id,
                    SosIncident.sender_user_id == user_obj.id,
                )
            )
        )
        db.execute(delete(RevokedToken).where(RevokedToken.user_id == user_obj.id))
        db.execute(delete(EmergencyContact).where(EmergencyContact.user_id == user_obj.id))

        # 3. Scrub personal identifiers from historical audit logs for this student
        db.execute(
            update(ActivityLog)
            .where(ActivityLog.actor_id == user_obj.id)
            .values(actor_id=None)
        )
        db.execute(
            update(ActivityLog)
            .where(
                ActivityLog.entity_type == "student_profile",
                ActivityLog.entity_id == student.id,
            )
            .values(
                entity_id=None,
                summary=f"Historical student lifecycle event #{student_id} (personal data removed).",
                details=None,
            )
        )

        # 4. Delete student profile and user login credentials
        db.delete(student)
        db.flush()
        db.delete(user_obj)
        db.flush()

        # 5. Record anonymized deletion audit entry without retaining personal identifiers
        record_activity(
            db,
            actor_id=actor_user.id,
            action="student_permanently_deleted",
            entity_type="student_profile",
            entity_id=None,
            summary=(
                f"Permanently deleted student record #{student_id} and removed associated personal/"
                f"biometric data ({anonymized_count} historical attendance record(s) anonymized)."
            ),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    for file_path in files_to_unlink:
        Path(file_path).unlink(missing_ok=True)

    return StudentDeleteResponse(
        deleted_student_id=student_id,
        message=(
            f"Permanently deleted {deleted_name} ({deleted_code}), removed login & biometric data, "
            f"and anonymized {anonymized_count} historical attendance record(s)."
        ),
        anonymized_attendance_records=anonymized_count,
    )


def update_student_consent(
    db: Session,
    *,
    student: StudentProfile,
    consent_given: bool,
    manual_attendance_only: Optional[bool] = None,
) -> StudentProfileOut:
    """
    Record biometric consent or process consent withdrawal + deletion of stored face data.
    When consent is withdrawn, reference embedding & stored reference photo are deleted immediately.
    """
    now_utc = datetime.now(timezone.utc)
    if consent_given:
        student.biometric_consent = True
        student.consent_granted_at = now_utc
        student.consent_withdrawn_at = None
        if manual_attendance_only is not None:
            student.manual_attendance_only = manual_attendance_only
    else:
        old_path = student.reference_image_path
        student.biometric_consent = False
        student.consent_withdrawn_at = now_utc
        student.reference_embedding = None
        student.reference_image_path = None
        student.preprocessing_version = None
        student.face_enrolled_at = None
        student.face_enrollment_status = "withdrawn"
        student.manual_attendance_only = True if manual_attendance_only is None else manual_attendance_only

        if old_path:
            Path(old_path).unlink(missing_ok=True)

    record_activity(
        db,
        actor_id=student.user_id,
        action="student_biometric_consent_updated",
        entity_type="student_profile",
        entity_id=student.id,
        summary=(
            f"Student {student.student_code} "
            f"{'granted biometric consent' if consent_given else 'withdrew biometric consent and deleted reference data'}."
        ),
    )
    db.commit()
    return _serialize_student(_load_student_full(db, student.id))


async def _read_face_upload(upload_file: UploadFile) -> tuple[bytes, str]:
    settings = get_settings()
    filename = Path(upload_file.filename or "face.jpg").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_FACE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload a JPG, JPEG, or PNG portrait photo.",
        )

    raw_bytes = await upload_file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image file is empty.")
    if len(raw_bytes) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    is_jpeg = raw_bytes[:3] == b"\xff\xd8\xff"
    is_png = raw_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    if not (is_jpeg or is_png):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file content. Upload a genuine JPG or PNG image.",
        )

    return raw_bytes, ".jpg" if is_jpeg else ".png"


async def enroll_student_face(
    db: Session,
    *,
    student: StudentProfile,
    upload_file: UploadFile,
) -> FaceEnrollmentResponse:
    """
    Validate consent and portrait photo using YOLOv8 Face + ArcFace ONNX,
    store the 512-D L2-normalized reference embedding privately, and update enrollment status.
    """
    if not student.biometric_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit biometric consent is required before uploading a reference face photo.",
        )

    raw_bytes, ext = await _read_face_upload(upload_file)
    result = extract_single_face_embedding(raw_bytes, mode="enrollment")

    if result.status != "ok" or result.embedding is None or result.quality is None:
        student.face_enrollment_status = "rejected" if student.face_enrollment_status != "enrolled" else "enrolled"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(result.reasons) or "Reference image did not pass face quality verification.",
        )

    settings = get_settings()
    ref_dir = settings.biometric_storage_path / "references"
    ref_dir.mkdir(parents=True, exist_ok=True)
    new_path = ref_dir / f"student_{student.id}_{uuid4().hex}{ext}"

    old_path = student.reference_image_path
    new_path.write_bytes(raw_bytes)

    try:
        student.reference_embedding = result.embedding
        student.preprocessing_version = result.preprocessing_version
        student.reference_image_path = str(new_path)
        student.face_enrollment_status = "enrolled"
        student.face_enrolled_at = datetime.now(timezone.utc)
        student.manual_attendance_only = False

        record_activity(
            db,
            actor_id=student.user_id,
            action="student_face_enrolled",
            entity_type="student_profile",
            entity_id=student.id,
            summary=f"Student {student.student_code} completed reference face enrollment.",
        )
        db.commit()
    except Exception:
        db.rollback()
        new_path.unlink(missing_ok=True)
        raise

    if old_path and old_path != str(new_path):
        Path(old_path).unlink(missing_ok=True)

    updated = _serialize_student(_load_student_full(db, student.id))
    return FaceEnrollmentResponse(
        student=updated,
        detected_face_count=result.detected_face_count,
        quality_metrics=FaceQualityMetricsOut(
            confidence=round(result.quality.confidence, 4),
            box_width=round(result.quality.box_width, 1),
            box_height=round(result.quality.box_height, 1),
            blur_laplacian=result.quality.blur_laplacian,
            brightness_mean=result.quality.brightness_mean,
            clipped_ratio=result.quality.clipped_ratio,
        ),
        message="Reference face validated and embedding stored securely.",
    )
