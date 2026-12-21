"""Two-photo attendance workflow service (YOLOv8 Face + ArcFace ONNX CPU pipeline)."""

from datetime import date, datetime, timezone
import logging
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.ml.face_pipeline import (
    ClassroomFaceEmbedding,
    EnrolledStudentCandidate,
    detect_and_embed_classroom_faces,
    evaluate_classroom_roster,
    extract_single_face_embedding,
)
from app.ml.arcface_recognizer import cosine_similarity
from app.ml.calibration import calibrated_confidence_pct
from app.ml.preprocessing import FaceQualityResult, VisionInferenceError
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.student import StudentProfile
from app.models.timetable import TimetableEntry, TimetableVersion
from app.models.user import User
from app.schemas.attendance import (
    AttendanceRecordOut,
    AttendanceSessionDetailOut,
    AttendanceSessionOut,
    ClassroomUploadResponse,
    DetectedFaceOverlayOut,
    ManualReviewRequest,
    StartAttendanceRequest,
    StudentAttendanceSessionOut,
    StudentSelfieResponse,
)
from app.services.activity_service import record_activity
from app.services.faculty_portal_service import _entry_belongs_to_teacher
from app.services.notifications_service import create_in_app_notifications
from app.services.student_service import _read_face_upload


def _serialize_record(rec: AttendanceRecord) -> AttendanceRecordOut:
    best_sim: Optional[float] = None
    if rec.classroom_similarity_ref is not None or rec.classroom_similarity_selfie is not None:
        sims = [s for s in (rec.classroom_similarity_ref, rec.classroom_similarity_selfie) if s is not None]
        best_sim = max(sims) if sims else None
    stu = rec.student
    return AttendanceRecordOut(
        id=rec.id,
        session_id=rec.session_id,
        student_id=rec.student_id,
        student_code=stu.student_code if stu else "ARCHIVED",
        student_name=stu.user.full_name if stu and stu.user else "Deleted Student (Anonymized)",
        batch=stu.batch if stu else None,
        manual_attendance_only=stu.manual_attendance_only if stu else False,
        face_enrollment_status=stu.face_enrollment_status if stu else "deleted",
        subject_name=rec.subject_name,
        submitted_at=rec.submitted_at,
        selfie_verification_status=rec.selfie_verification_status,
        selfie_similarity=rec.selfie_similarity,
        classroom_verification_status=rec.classroom_verification_status,
        classroom_similarity_ref=rec.classroom_similarity_ref,
        classroom_similarity_selfie=rec.classroom_similarity_selfie,
        calibrated_confidence_pct=(
            calibrated_confidence_pct(best_sim)
            if best_sim is not None and rec.classroom_face_index is not None
            else None
        ),
        classroom_face_index=rec.classroom_face_index,
        final_status=rec.final_status,
        manual_review_required=rec.manual_review_required,
        decision_notes=rec.decision_notes,
        reviewed_by_name=rec.reviewed_by.full_name if rec.reviewed_by else None,
        reviewed_at=rec.reviewed_at,
        correction_reason=rec.correction_reason,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
    )


def _session_counts(records: list[AttendanceRecord]) -> dict[str, int]:
    return {
        "total_students": len(records),
        "submitted_count": sum(1 for r in records if r.submitted_at is not None),
        "present_count": sum(1 for r in records if r.final_status == "present"),
        "not_sure_count": sum(1 for r in records if r.final_status == "not_sure"),
        "absent_count": sum(1 for r in records if r.final_status == "absent"),
        "pending_count": sum(1 for r in records if r.final_status == "pending"),
    }


def _serialize_session(session: AttendanceSession) -> AttendanceSessionOut:
    counts = _session_counts(session.records)
    return AttendanceSessionOut(
        id=session.id,
        faculty_id=session.faculty_id,
        faculty_name=session.faculty.full_name,
        academic_year_id=session.academic_year_id,
        academic_year_label=session.academic_year.label,
        semester_id=session.semester_id,
        semester_name=session.semester.name,
        class_id=session.class_id,
        class_name=session.academic_class.name,
        class_code=session.academic_class.code,
        section_id=session.section_id,
        section_name=session.section.name,
        timetable_entry_id=session.timetable_entry_id,
        subject_name=session.subject_name,
        subject_code=session.subject_code,
        batch=session.batch,
        session_date=session.session_date,
        status=session.status,
        classroom_photo_uploaded=bool(session.classroom_photo_uploaded_at),
        classroom_photo_uploaded_at=session.classroom_photo_uploaded_at,
        classroom_faces_detected=session.classroom_faces_detected,
        classroom_usable_faces=session.classroom_usable_faces,
        unidentified_faces_count=session.classroom_unidentified_faces,
        classroom_image_width=session.classroom_image_width,
        classroom_image_height=session.classroom_image_height,
        classroom_processing_ms=session.classroom_processing_ms,
        classroom_extraction_notes=session.classroom_extraction_notes,
        started_at=session.started_at,
        closed_at=session.closed_at,
        **counts,
    )


def _load_session_full(db: Session, session_id: int) -> AttendanceSession:
    session = (
        db.execute(
            select(AttendanceSession)
            .options(
                joinedload(AttendanceSession.faculty),
                joinedload(AttendanceSession.academic_year),
                joinedload(AttendanceSession.semester),
                joinedload(AttendanceSession.academic_class),
                joinedload(AttendanceSession.section),
                joinedload(AttendanceSession.records)
                .joinedload(AttendanceRecord.student)
                .joinedload(StudentProfile.user),
                joinedload(AttendanceSession.records).joinedload(AttendanceRecord.reviewed_by),
            )
            .where(AttendanceSession.id == session_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found.")
    return session


def _cached_classroom_faces(session: AttendanceSession) -> list[ClassroomFaceEmbedding]:
    raw = session.classroom_face_embeddings or []
    dummy_q = FaceQualityResult(
        usable=True,
        confidence=1.0,
        box_width=0.0,
        box_height=0.0,
        blur_laplacian=0.0,
        brightness_mean=0.0,
        clipped_ratio=0.0,
    )
    return [
        ClassroomFaceEmbedding(
            face_index=int(item["face_index"]),
            bbox_xyxy=tuple(item["bbox_xyxy"]),
            confidence=float(item["confidence"]),
            quality=dummy_q,
            embedding=list(item["embedding"]),
        )
        for item in raw
        if isinstance(item, dict) and item.get("usable", True) and item.get("embedding")
    ]


def _build_detected_face_overlays(session: AttendanceSession) -> list[DetectedFaceOverlayOut]:
    """Assemble safe visual bounding-box overlays (without raw embeddings) for Faculty UI."""
    raw = session.classroom_face_embeddings or []
    records_by_face: dict[int, list[AttendanceRecord]] = {}
    for rec in session.records:
        if rec.classroom_face_index is not None:
            records_by_face.setdefault(rec.classroom_face_index, []).append(rec)

    overlays: list[DetectedFaceOverlayOut] = []
    for item in raw:
        if not isinstance(item, dict) or "bbox_xyxy" not in item:
            continue
        face_idx = int(item["face_index"])
        bbox = [float(v) for v in item["bbox_xyxy"]]
        usable = bool(item.get("usable", True))
        reasons = item.get("reasons") or []
        linked = records_by_face.get(face_idx, [])

        if len(linked) == 1:
            rec = linked[0]
            sims = [s for s in (rec.classroom_similarity_ref, rec.classroom_similarity_selfie) if s is not None]
            conf_pct = calibrated_confidence_pct(max(sims)) if sims else None
            stu_name = rec.student.user.full_name if rec.student and rec.student.user else "Deleted Student"
            stu_code = rec.student.student_code if rec.student else "ARCHIVED"
            stu_batch = rec.student.batch if rec.student else None
            if rec.final_status == "present":
                overlays.append(
                    DetectedFaceOverlayOut(
                        face_index=face_idx,
                        bbox_xyxy=bbox,
                        status="verified",
                        label=f"{stu_name} ({stu_code})" if rec.student else "Archived Student",
                        matched_student_id=rec.student_id,
                        matched_student_code=stu_code if rec.student else None,
                        matched_student_name=stu_name if rec.student else None,
                        matched_batch=stu_batch,
                        attendance_record_id=rec.id,
                        calibrated_confidence_pct=conf_pct,
                    )
                )
                continue
            if rec.final_status == "not_sure":
                overlays.append(
                    DetectedFaceOverlayOut(
                        face_index=face_idx,
                        bbox_xyxy=bbox,
                        status="uncertain",
                        label=f"NOT SURE — {stu_name}",
                        matched_student_id=rec.student_id,
                        matched_student_code=stu_code if rec.student else None,
                        matched_student_name=stu_name if rec.student else None,
                        matched_batch=stu_batch,
                        attendance_record_id=rec.id,
                        calibrated_confidence_pct=conf_pct,
                        quality_note=rec.decision_notes,
                    )
                )
                continue

        if len(linked) > 1:
            names = ", ".join(
                (r.student.user.full_name if r.student and r.student.user else "Archived Student")
                for r in linked[:2]
            )
            overlays.append(
                DetectedFaceOverlayOut(
                    face_index=face_idx,
                    bbox_xyxy=bbox,
                    status="uncertain",
                    label=f"NOT SURE — Ambiguous ({names})",
                    attendance_record_id=linked[0].id,
                    quality_note="Multiple registered students matched similarly to this face.",
                )
            )
            continue

        if not usable:
            overlays.append(
                DetectedFaceOverlayOut(
                    face_index=face_idx,
                    bbox_xyxy=bbox,
                    status="uncertain",
                    label=f"NOT SURE — Face #{face_idx + 1}",
                    quality_note="; ".join(str(r) for r in reasons) or "Poor quality or partially occluded face.",
                )
            )
            continue

        overlays.append(
            DetectedFaceOverlayOut(
                face_index=face_idx,
                bbox_xyxy=bbox,
                status="unidentified",
                label=f"Unidentified Face #{face_idx + 1}",
                quality_note="No registered student in this section matched above uncertainty range.",
            )
        )

    overlays.sort(key=lambda o: o.face_index)
    return overlays


def start_attendance_session(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    payload: StartAttendanceRequest,
) -> AttendanceSessionDetailOut:
    """Create a live attendance window for a faculty's HOD-assigned timetable entry or subject."""
    if payload.timetable_entry_id is None and payload.assignment_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select either a scheduled timetable slot or an assigned subject.",
        )

    session_date = payload.session_date or date.today()
    batch_filter: Optional[str] = None
    timetable_entry_id: Optional[int] = None

    if payload.timetable_entry_id is not None:
        entry = (
            db.execute(
                select(TimetableEntry)
                .options(joinedload(TimetableEntry.timetable_version).joinedload(TimetableVersion.timetable))
                .where(TimetableEntry.id == payload.timetable_entry_id)
            )
            .scalar_one_or_none()
        )
        if not entry or not entry.timetable_version or not entry.timetable_version.is_latest:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Published timetable slot not found.",
            )
        if not _entry_belongs_to_teacher(entry, teacher):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to this timetable slot.",
            )
        tt = entry.timetable_version.timetable
        academic_year_id = tt.academic_year_id
        semester_id = tt.semester_id
        department_id = tt.department_id
        class_id = tt.class_id
        section_id = tt.section_id
        subject_name = entry.subject_name
        subject_code = entry.subject_code
        batch_filter = entry.batch
        timetable_entry_id = entry.id
    else:
        assignment = (
            db.execute(
                select(TeacherAssignment).where(TeacherAssignment.id == payload.assignment_id)
            )
            .scalar_one_or_none()
        )
        if not assignment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
        if assignment.teacher_id != teacher.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You may only start attendance for your own assigned classes.",
            )
        academic_year_id = assignment.academic_year_id
        semester_id = assignment.semester_id
        department_id = teacher.department_id
        class_id = assignment.class_id
        section_id = assignment.section_id
        subject_name = assignment.subject_name
        subject_code = assignment.subject_code

    existing_open = (
        db.execute(
            select(AttendanceSession).where(
                AttendanceSession.faculty_id == teacher.id,
                AttendanceSession.class_id == class_id,
                AttendanceSession.section_id == section_id,
                AttendanceSession.subject_name == subject_name,
                AttendanceSession.session_date == session_date,
                AttendanceSession.status == "open",
            )
        )
        .scalar_one_or_none()
    )
    if existing_open:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An open attendance session already exists for {subject_name} on {session_date}.",
        )

    session = AttendanceSession(
        faculty_id=teacher.id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        timetable_entry_id=timetable_entry_id,
        subject_name=subject_name,
        subject_code=subject_code,
        batch=batch_filter,
        session_date=session_date,
        status="open",
    )

    try:
        db.add(session)
        db.flush()

        # Pre-create clean roster rows for active enrolled students in this class/section (+ batch)
        stu_stmt = select(StudentProfile).where(
            StudentProfile.academic_year_id == academic_year_id,
            StudentProfile.class_id == class_id,
            StudentProfile.section_id == section_id,
            StudentProfile.is_active.is_(True),
        )
        if batch_filter:
            stu_stmt = stu_stmt.where(StudentProfile.batch == batch_filter)

        students = list(db.execute(stu_stmt).scalars().all())
        for stu in students:
            needs_manual_alt = (
                stu.manual_attendance_only
                or not stu.biometric_consent
                or stu.reference_embedding is None
            )
            db.add(
                AttendanceRecord(
                    session_id=session.id,
                    student_id=stu.id,
                    faculty_id=teacher.id,
                    class_id=class_id,
                    section_id=section_id,
                    timetable_entry_id=timetable_entry_id,
                    subject_name=subject_name,
                    selfie_verification_status="manual_exempt" if needs_manual_alt else "pending",
                    classroom_verification_status="manual_exempt" if needs_manual_alt else "pending",
                    final_status="not_sure" if needs_manual_alt else "pending",
                    manual_review_required=needs_manual_alt,
                    decision_notes=(
                        "Manual attendance alternative / biometric enrollment incomplete — faculty manual entry required."
                        if needs_manual_alt
                        else None
                    ),
                )
            )

        record_activity(
            db,
            actor_id=actor_user.id,
            action="attendance_session_started",
            entity_type="attendance_session",
            entity_id=session.id,
            summary=f"{teacher.full_name} started attendance for {subject_name} ({len(students)} student(s)).",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active attendance session already exists for this class and subject.",
        ) from exc
    except Exception:
        db.rollback()
        raise

    loaded = _load_session_full(db, session.id)
    base = _serialize_session(loaded)
    return AttendanceSessionDetailOut(
        **base.model_dump(),
        records=[
            _serialize_record(r)
            for r in sorted(
                loaded.records,
                key=lambda rec: rec.student.student_code if rec.student else f"ZZZ-{rec.id:08d}",
            )
        ],
        detected_faces=_build_detected_face_overlays(loaded),
    )


def list_faculty_sessions(db: Session, teacher: TeacherProfile) -> list[AttendanceSessionOut]:
    sessions = list(
        db.execute(
            select(AttendanceSession)
            .options(
                joinedload(AttendanceSession.faculty),
                joinedload(AttendanceSession.academic_year),
                joinedload(AttendanceSession.semester),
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
    return [_serialize_session(s) for s in sessions]


def get_faculty_session_detail(
    db: Session,
    *,
    teacher: TeacherProfile,
    session_id: int,
) -> AttendanceSessionDetailOut:
    session = _load_session_full(db, session_id)
    if session.faculty_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access another faculty member's attendance session.",
        )
    base = _serialize_session(session)
    return AttendanceSessionDetailOut(
        **base.model_dump(),
        records=[
            _serialize_record(r)
            for r in sorted(
                session.records,
                key=lambda rec: rec.student.student_code if rec.student else f"ZZZ-{rec.id:08d}",
            )
        ],
        detected_faces=_build_detected_face_overlays(session),
    )


def get_classroom_photo_file(
    db: Session,
    *,
    teacher: TeacherProfile,
    session_id: int,
) -> tuple[Path, str]:
    """Return the verified disk path and media type for a faculty-owned session's classroom photo."""
    session = _load_session_full(db, session_id)
    if session.faculty_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access another faculty member's classroom photograph.",
        )
    if not session.classroom_photo_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No classroom photograph has been uploaded for this session yet.",
        )
    photo_path = Path(session.classroom_photo_path)
    if not photo_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored classroom photograph could not be located on disk.",
        )
    media_type = "image/png" if photo_path.suffix.lower() == ".png" else "image/jpeg"
    return photo_path, media_type


def _sync_enrolled_students_into_session(db: Session, session: AttendanceSession) -> None:
    """Ensure every active enrolled student in the session's cohort has a roster record."""
    existing_ids = {rec.student_id for rec in session.records}
    stu_stmt = select(StudentProfile).options(joinedload(StudentProfile.user)).where(
        StudentProfile.academic_year_id == session.academic_year_id,
        StudentProfile.class_id == session.class_id,
        StudentProfile.section_id == session.section_id,
        StudentProfile.is_active.is_(True),
    )
    if session.batch:
        stu_stmt = stu_stmt.where(StudentProfile.batch == session.batch)

    students = list(db.execute(stu_stmt).scalars().all())
    added = False
    for stu in students:
        if stu.id in existing_ids:
            continue
        needs_manual_alt = (
            stu.manual_attendance_only
            or not stu.biometric_consent
            or stu.reference_embedding is None
        )
        rec = AttendanceRecord(
            session_id=session.id,
            student_id=stu.id,
            faculty_id=session.faculty_id,
            class_id=session.class_id,
            section_id=session.section_id,
            timetable_entry_id=session.timetable_entry_id,
            subject_name=session.subject_name,
            selfie_verification_status="manual_exempt" if needs_manual_alt else "pending",
            classroom_verification_status="manual_exempt" if needs_manual_alt else "pending",
            final_status="not_sure" if needs_manual_alt else "pending",
            manual_review_required=needs_manual_alt,
            decision_notes=(
                "Manual attendance alternative / biometric enrollment incomplete — faculty manual entry required."
                if needs_manual_alt
                else None
            ),
        )
        rec.student = stu
        db.add(rec)
        session.records.append(rec)
        added = True
    if added:
        db.flush()


def _evaluate_session_roster_against_classroom(
    session: AttendanceSession,
    classroom_faces: list[ClassroomFaceEmbedding],
    classroom_notes: Optional[str],
) -> None:
    """
    Compare detected classroom faces against ALL registered biometric student profiles in the
    session (incorporating live selfies when submitted).

    Manual-exempt or un-enrolled students remain flagged for manual attendance and are never
    falsely verified against biometric detections. Previously manually reviewed records are kept intact.
    """
    candidates: list[EnrolledStudentCandidate] = []
    record_by_student: dict[int, AttendanceRecord] = {}

    for rec in session.records:
        if rec.reviewed_at is not None or rec.student is None:
            continue
        stu = rec.student
        if stu.manual_attendance_only or not stu.biometric_consent or stu.reference_embedding is None:
            rec.selfie_verification_status = "manual_exempt"
            rec.classroom_verification_status = "manual_exempt"
            rec.final_status = "not_sure"
            rec.manual_review_required = True
            rec.decision_notes = (
                "Manual attendance alternative / biometric enrollment incomplete — faculty manual entry required."
            )
            continue

        record_by_student[stu.id] = rec
        selfie_submitted = rec.submitted_at is not None
        selfie_status = rec.selfie_verification_status if selfie_submitted else "missing"
        candidates.append(
            EnrolledStudentCandidate(
                student_id=stu.id,
                reference_embedding=stu.reference_embedding,
                reference_preprocessing_version=stu.preprocessing_version,
                selfie_submitted=selfie_submitted,
                selfie_status=selfie_status,  # type: ignore[arg-type]
                selfie_embedding=rec.selfie_embedding,
                selfie_similarity=rec.selfie_similarity,
                selfie_reasons=(
                    [rec.decision_notes]
                    if selfie_submitted and selfie_status != "verified" and rec.decision_notes
                    else []
                ),
            )
        )

    if not candidates:
        return

    decisions = evaluate_classroom_roster(
        candidates=candidates,
        classroom_faces=classroom_faces,
        classroom_extraction_reasons=[classroom_notes] if classroom_notes else (),
    )
    for stu_id, d in decisions.items():
        rec = record_by_student[stu_id]
        rec.classroom_verification_status = d.classroom_status
        rec.classroom_similarity_ref = d.classroom_similarity_ref
        rec.classroom_similarity_selfie = d.classroom_similarity_selfie
        rec.classroom_face_index = d.matched_face_index
        rec.final_status = d.final_status
        rec.manual_review_required = d.final_status == "not_sure"
        rec.decision_notes = "; ".join(d.decision_reasons) if d.decision_reasons else None


async def upload_classroom_photo(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    session_id: int,
    upload_file: UploadFile,
) -> ClassroomUploadResponse:
    """
    Detect all individual faces in the faculty's classroom photograph using YOLOv8 Face,
    embed each valid face with ArcFace ONNX, and verify against registered student profiles.
    Rejects unusable/blurry photos before mutating session state.
    """
    session = _load_session_full(db, session_id)
    if session.faculty_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to upload photos for this session.",
        )
    if session.status == "closed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This attendance session is closed. Historical attendance cannot be modified by re-uploading classroom photos.",
        )

    raw_bytes, ext = await _read_face_upload(upload_file)
    try:
        extraction = detect_and_embed_classroom_faces(raw_bytes)
    except VisionInferenceError as exc:
        logging.getLogger("class_sphere.attendance").warning(
            "Vision inference error during classroom upload for session %s: %s", session.id, exc
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Face detection could not process this photograph: {exc}",
        ) from exc
    except Exception as exc:
        logging.getLogger("class_sphere.attendance").exception(
            "Unexpected image processing failure for attendance session %s", session.id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while processing the classroom photograph. No attendance records were changed.",
        ) from exc

    if extraction.status == "unusable":
        reason_detail = "; ".join(extraction.reasons) if extraction.reasons else "Image quality check failed."
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Classroom photograph rejected as unusable: {reason_detail} Please capture and upload another clear photograph.",
        )

    settings = get_settings()
    cls_dir = settings.biometric_storage_path / "classrooms"
    cls_dir.mkdir(parents=True, exist_ok=True)
    photo_path = cls_dir / f"session_{session.id}_{uuid4().hex}{ext}"
    old_path = session.classroom_photo_path
    try:
        photo_path.write_bytes(raw_bytes)
    except OSError as exc:
        logging.getLogger("class_sphere.attendance").exception(
            "Failed storing classroom photograph for session %s", session.id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded classroom photograph. No attendance records were changed.",
        ) from exc

    notes_parts = list(extraction.reasons)
    if extraction.unusable_count > 0:
        notes_parts.insert(
            0,
            f"{extraction.unusable_count} of {extraction.total_detections} detected face(s) did not pass size/blur/clipping checks.",
        )
    combined_notes = "; ".join(notes_parts) if notes_parts else None

    try:
        session.classroom_photo_path = str(photo_path)
        session.classroom_photo_uploaded_at = datetime.now(timezone.utc)
        session.classroom_faces_detected = extraction.total_detections
        session.classroom_usable_faces = len(extraction.usable_faces)
        session.classroom_image_width = extraction.image_width
        session.classroom_image_height = extraction.image_height
        session.classroom_processing_ms = extraction.processing_ms
        session.classroom_extraction_notes = combined_notes
        emb_by_idx = {f.face_index: f.embedding for f in extraction.usable_faces}
        all_items = extraction.all_detections or []
        if all_items:
            session.classroom_face_embeddings = [
                {
                    "face_index": d.face_index,
                    "bbox_xyxy": [round(float(v), 2) for v in d.bbox_xyxy],
                    "confidence": round(float(d.detection_confidence), 4),
                    "usable": d.usable,
                    "reasons": d.reasons,
                    "embedding": emb_by_idx.get(d.face_index),
                }
                for d in all_items
            ]
        else:
            session.classroom_face_embeddings = [
                {
                    "face_index": f.face_index,
                    "bbox_xyxy": [round(float(v), 2) for v in f.bbox_xyxy],
                    "confidence": round(float(f.confidence), 4),
                    "usable": True,
                    "reasons": [],
                    "embedding": f.embedding,
                }
                for f in extraction.usable_faces
            ]

        _sync_enrolled_students_into_session(db, session)
        _evaluate_session_roster_against_classroom(session, extraction.usable_faces, combined_notes)

        overlays = _build_detected_face_overlays(session)
        unid_count = sum(1 for o in overlays if o.status == "unidentified")
        session.classroom_unidentified_faces = unid_count

        record_activity(
            db,
            actor_id=actor_user.id,
            action="classroom_photo_processed",
            entity_type="attendance_session",
            entity_id=session.id,
            summary=(
                f"Processed classroom photo for {session.subject_name}: "
                f"{extraction.total_detections} face(s) detected, {len(extraction.usable_faces)} usable, "
                f"{unid_count} unidentified."
            ),
        )
        db.commit()
    except HTTPException:
        db.rollback()
        photo_path.unlink(missing_ok=True)
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        photo_path.unlink(missing_ok=True)
        logging.getLogger("class_sphere.attendance").exception(
            "Database error saving attendance results for session %s", session.id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="A database error prevented saving attendance results. Existing records were preserved.",
        ) from exc
    except Exception as exc:
        db.rollback()
        photo_path.unlink(missing_ok=True)
        logging.getLogger("class_sphere.attendance").exception(
            "Unexpected error saving attendance results for session %s", session.id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while saving attendance. Existing records were preserved.",
        ) from exc

    if old_path and old_path != str(photo_path):
        Path(old_path).unlink(missing_ok=True)

    detail = get_faculty_session_detail(db, teacher=teacher, session_id=session.id)
    msg = (
        f"Processed photo: {detail.present_count} Present, {detail.absent_count} Absent, "
        f"{detail.not_sure_count} Not Sure, {detail.unidentified_faces_count} unidentified face(s) detected."
        if extraction.usable_faces
        else f"Valid-quality classroom photo processed with 0 faces detected — {detail.absent_count} unmatched enrolled student(s) marked Absent."
    )
    return ClassroomUploadResponse(session=detail, message=msg)


def close_attendance_session(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    session_id: int,
) -> AttendanceSessionDetailOut:
    """
    Close the attendance window: stop student submissions, finalize undetected pending students as Absent,
    and preserve Present and Not Sure (manual review) statuses.
    """
    session = _load_session_full(db, session_id)
    if session.faculty_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to close another faculty member's session.",
        )
    if session.status == "closed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This attendance session is already closed.",
        )

    session.status = "closed"
    session.closed_at = datetime.now(timezone.utc)

    for rec in session.records:
        if rec.reviewed_at is not None or rec.student is None:
            continue
        if rec.final_status == "pending":
            if rec.student.manual_attendance_only or not rec.student.biometric_consent or rec.student.reference_embedding is None:
                rec.selfie_verification_status = "manual_exempt"
                rec.classroom_verification_status = "manual_exempt"
                rec.final_status = "not_sure"
                rec.manual_review_required = True
                rec.decision_notes = "Manual attendance alternative — pending faculty confirmation."
            elif rec.submitted_at is not None and session.classroom_photo_uploaded_at is None:
                rec.final_status = "not_sure"
                rec.manual_review_required = True
                rec.decision_notes = (
                    rec.decision_notes
                    or "Classroom verification photo was not uploaded — manual review required."
                )
            else:
                if rec.submitted_at is None:
                    rec.selfie_verification_status = "missing"
                rec.classroom_verification_status = (
                    "not_found" if session.classroom_photo_uploaded_at else "missing"
                )
                rec.final_status = "absent"
                rec.manual_review_required = False
                rec.decision_notes = (
                    "Not detected or matched in classroom photograph before attendance window closed."
                    if session.classroom_photo_uploaded_at
                    else "Classroom verification photograph was not uploaded before attendance window closed."
                )

    for rec in session.records:
        if rec.student is None:
            continue
        create_in_app_notifications(
            db,
            recipient_user_ids=[rec.student.user_id],
            sender_user_id=actor_user.id,
            notification_type="attendance_update",
            title=f"Attendance Closed: {session.subject_name}",
            message=(
                f"Attendance for {session.subject_name} on {session.session_date} was closed. "
                f"Your recorded status: {rec.final_status.replace('_', ' ').upper()}."
            ),
            related_entity_type="attendance_session",
            related_record_id=session.id,
        )

    record_activity(
        db,
        actor_id=actor_user.id,
        action="attendance_session_closed",
        entity_type="attendance_session",
        entity_id=session.id,
        summary=f"Closed attendance session #{session.id} ({session.subject_name}).",
    )
    db.commit()
    return get_faculty_session_detail(db, teacher=teacher, session_id=session.id)


def review_attendance_record(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    record_id: int,
    payload: ManualReviewRequest,
) -> AttendanceRecordOut:
    """Record a faculty member's audited manual correction for an uncertain/exempt attendance record."""
    rec = (
        db.execute(
            select(AttendanceRecord)
            .options(
                joinedload(AttendanceRecord.student).joinedload(StudentProfile.user),
                joinedload(AttendanceRecord.reviewed_by),
            )
            .where(AttendanceRecord.id == record_id)
        )
        .scalar_one_or_none()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found.")
    if rec.faculty_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only review records belonging to your own attendance sessions.",
        )

    if rec.student is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This historical attendance record belongs to a deleted student and cannot be modified.",
        )

    rec.final_status = payload.final_status
    rec.manual_review_required = False
    rec.reviewed_by_user_id = actor_user.id
    rec.reviewed_at = datetime.now(timezone.utc)
    rec.correction_reason = payload.correction_reason.strip()

    create_in_app_notifications(
        db,
        recipient_user_ids=[rec.student.user_id],
        sender_user_id=actor_user.id,
        notification_type="attendance_update",
        title=f"Attendance Updated: {rec.subject_name}",
        message=(
            f"{teacher.full_name} updated your {rec.subject_name} attendance status to "
            f"{payload.final_status.upper()} ({rec.correction_reason})."
        ),
        related_entity_type="attendance_record",
        related_record_id=rec.id,
    )

    record_activity(
        db,
        actor_id=actor_user.id,
        action="attendance_manual_correction",
        entity_type="attendance_record",
        entity_id=rec.id,
        summary=(
            f"{teacher.full_name} manually set {rec.student.student_code} to "
            f"{payload.final_status.upper()} ({rec.correction_reason})."
        ),
    )
    db.commit()
    db.expire(rec)

    refreshed = (
        db.execute(
            select(AttendanceRecord)
            .options(
                joinedload(AttendanceRecord.student).joinedload(StudentProfile.user),
                joinedload(AttendanceRecord.reviewed_by),
            )
            .where(AttendanceRecord.id == rec.id)
        )
        .scalar_one()
    )
    return _serialize_record(refreshed)


def list_student_sessions(db: Session, student: StudentProfile) -> list[StudentAttendanceSessionOut]:
    """Return active/historical attendance sessions for this student, safely handling unenrolled students."""
    stmt = (
        select(AttendanceSession)
        .options(
            joinedload(AttendanceSession.faculty),
            joinedload(AttendanceSession.academic_class),
            joinedload(AttendanceSession.section),
            joinedload(AttendanceSession.records)
            .joinedload(AttendanceRecord.student)
            .joinedload(StudentProfile.user),
            joinedload(AttendanceSession.records).joinedload(AttendanceRecord.reviewed_by),
        )
        .order_by(AttendanceSession.started_at.desc())
    )
    if student.class_id is not None and student.section_id is not None:
        stmt = stmt.where(
            (
                (AttendanceSession.academic_year_id == student.academic_year_id)
                & (AttendanceSession.class_id == student.class_id)
                & (AttendanceSession.section_id == student.section_id)
            )
            | AttendanceSession.records.any(AttendanceRecord.student_id == student.id)
        )
    else:
        stmt = stmt.where(AttendanceSession.records.any(AttendanceRecord.student_id == student.id))

    sessions = list(db.execute(stmt).unique().scalars().all())
    results: list[StudentAttendanceSessionOut] = []
    for s in sessions:
        my_rec = next((r for r in s.records if r.student_id == student.id), None)
        if my_rec is None:
            if s.batch and student.batch and s.batch.upper() != student.batch.upper():
                continue
            if s.batch and not student.batch:
                continue
        results.append(
            StudentAttendanceSessionOut(
                session_id=s.id,
                subject_name=s.subject_name,
                subject_code=s.subject_code,
                faculty_name=s.faculty.full_name,
                class_name=s.academic_class.name,
                section_name=s.section.name,
                batch=s.batch,
                session_date=s.session_date,
                status=s.status,
                started_at=s.started_at,
                closed_at=s.closed_at,
                classroom_photo_uploaded=bool(s.classroom_photo_uploaded_at),
                my_record=_serialize_record(my_rec) if my_rec else None,
            )
        )
    return results


async def submit_student_selfie(
    db: Session,
    *,
    student: StudentProfile,
    session_id: int,
    upload_file: UploadFile,
) -> StudentSelfieResponse:
    """
    Validate an open attendance session & student scope, verify selfie vs registered reference
    embedding locally, and complete two-photo matching immediately if classroom photo is present.
    """
    session = _load_session_full(db, session_id)
    if session.status != "open":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This attendance session is closed. No further selfies can be submitted.",
        )

    if (
        session.academic_year_id != student.academic_year_id
        or session.class_id != student.class_id
        or session.section_id != student.section_id
        or (session.batch and (not student.batch or session.batch.upper() != student.batch.upper()))
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not enrolled in this attendance session's class, section, or batch.",
        )

    if student.manual_attendance_only or not student.biometric_consent or student.reference_embedding is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Reference face enrollment is required for selfie verification. Complete face enrollment "
                "or ask your faculty to confirm your manual attendance alternative."
            ),
        )

    rec = next((r for r in session.records if r.student_id == student.id), None)
    if rec and rec.submitted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a selfie for this attendance session.",
        )

    raw_bytes, ext = await _read_face_upload(upload_file)
    selfie_res = extract_single_face_embedding(raw_bytes, mode="selfie")

    settings = get_settings()
    selfie_dir = settings.biometric_storage_path / "selfies"
    selfie_dir.mkdir(parents=True, exist_ok=True)
    selfie_path = selfie_dir / f"session_{session.id}_student_{student.id}_{uuid4().hex}{ext}"
    selfie_path.write_bytes(raw_bytes)

    now_utc = datetime.now(timezone.utc)
    try:
        if rec is None:
            rec = AttendanceRecord(
                session_id=session.id,
                student_id=student.id,
                faculty_id=session.faculty_id,
                class_id=session.class_id,
                section_id=session.section_id,
                timetable_entry_id=session.timetable_entry_id,
                subject_name=session.subject_name,
            )
            db.add(rec)
            db.flush()

        rec.submitted_at = now_utc
        rec.selfie_image_path = str(selfie_path)
        rec.selfie_embedding = selfie_res.embedding
        rec.selfie_preprocessing_version = selfie_res.preprocessing_version

        settings = get_settings()
        selfie_sim: Optional[float] = None
        if selfie_res.status == "ok" and selfie_res.embedding is not None:
            selfie_sim = round(cosine_similarity(selfie_res.embedding, student.reference_embedding), 4)
            if selfie_sim >= settings.FACE_SELFIE_MATCH_THRESHOLD:
                rec.selfie_verification_status = "verified"
                selfie_notes = []
            else:
                rec.selfie_verification_status = "uncertain"
                selfie_notes = [
                    f"Selfie-to-reference cosine similarity ({selfie_sim:.4f}) is below configured threshold "
                    f"({settings.FACE_SELFIE_MATCH_THRESHOLD:.2f})."
                ]
        else:
            rec.selfie_verification_status = "uncertain"
            selfie_notes = selfie_res.reasons or ["Selfie face quality/detection check was uncertain."]

        rec.selfie_similarity = selfie_sim

        if session.classroom_photo_uploaded_at is not None:
            if selfie_notes:
                rec.decision_notes = "; ".join(selfie_notes)
            classroom_faces = _cached_classroom_faces(session)
            _evaluate_session_roster_against_classroom(
                session,
                classroom_faces,
                session.classroom_extraction_notes,
            )
        else:
            # Wait for classroom photo before marking Present/Not Sure unless selfie itself was uncertain
            rec.classroom_verification_status = "pending"
            if rec.selfie_verification_status == "verified":
                rec.final_status = "pending"
                rec.manual_review_required = False
                rec.decision_notes = "Selfie matched registered reference; waiting for classroom photograph."
            else:
                rec.final_status = "not_sure"
                rec.manual_review_required = True
                rec.decision_notes = "; ".join(selfie_notes)

        record_activity(
            db,
            actor_id=student.user_id,
            action="attendance_selfie_submitted",
            entity_type="attendance_record",
            entity_id=rec.id,
            summary=(
                f"Student {student.student_code} submitted attendance selfie for "
                f"{session.subject_name} (selfie_status={rec.selfie_verification_status})."
            ),
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        selfie_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate attendance submission rejected.",
        ) from exc
    except Exception:
        db.rollback()
        selfie_path.unlink(missing_ok=True)
        raise

    loaded = (
        db.execute(
            select(AttendanceRecord)
            .options(
                joinedload(AttendanceRecord.student).joinedload(StudentProfile.user),
                joinedload(AttendanceRecord.reviewed_by),
            )
            .where(AttendanceRecord.id == rec.id)
        )
        .scalar_one()
    )
    msg = (
        "Selfie accepted and verified against both your reference photo and classroom photograph."
        if loaded.final_status == "present"
        else "Selfie uploaded and evaluated. Awaiting classroom photo or faculty review."
    )
    return StudentSelfieResponse(message=msg, record=_serialize_record(loaded))
