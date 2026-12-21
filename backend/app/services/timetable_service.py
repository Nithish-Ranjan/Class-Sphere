"""Timetable validation, recipient detection, publishing, and version history service."""

import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

import anyio
from fastapi import HTTPException, UploadFile, status
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.timetable import Timetable, TimetableEntry, TimetableRecipient, TimetableVersion
from app.models.user import User
from app.schemas.timetable import (
    ExtractionMetadataOut,
    RecipientDetectionResponse,
    RecipientTeacherOut,
    TimetableEntryInput,
    TimetableEntryOut,
    TimetableExtractionResponse,
    TimetablePublishResponse,
    TimetableRecipientRecordOut,
    TimetableSummaryOut,
    TimetableVersionOut,
)
from app.services.academic_service import validate_academic_scope
from app.services.activity_service import record_activity
from app.services.gemini_timetable_service import (
    GeminiExtractionError,
    extract_timetable_with_gemini,
)
from app.services.notifications_service import create_in_app_notifications
from app.services.timetable_validator import _parse_time_to_minutes, validate_timetable_entries

DAY_SORT_ORDER = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}


def _entry_chronological_key(entry: TimetableEntry | TimetableEntryOut) -> tuple[int, int, int, str, int]:
    start_min = _parse_time_to_minutes(entry.start_time)[0]
    return (
        DAY_SORT_ORDER.get(entry.day_of_week, 99),
        start_min if start_min is not None else 9999,
        entry.period_number if entry.period_number is not None else 999,
        entry.batch or "",
        entry.sort_order,
    )

logger = logging.getLogger("class_sphere.timetable")

ALLOWED_TIMETABLE_EXTENSIONS: dict[str, tuple[str, ...]] = {
    ".jpg": ("image/jpeg",),
    ".jpeg": ("image/jpeg",),
    ".png": ("image/png",),
    ".pdf": ("application/pdf",),
}


def _sanitize_filename(filename: str) -> str:
    """Remove path components and unsafe characters from user-supplied filenames."""
    base_name = Path(filename or "timetable").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    return cleaned[:180] or "timetable"


def _verify_magic_bytes(content: bytes, extension: str) -> str:
    """Inspect leading bytes to verify the uploaded file matches its declared extension."""
    if extension in {".jpg", ".jpeg"}:
        if not content.startswith(b"\xff\xd8\xff"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file does not appear to be a valid JPEG image.",
            )
        return "image/jpeg"

    if extension == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file does not appear to be a valid PNG image.",
            )
        return "image/png"

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file does not appear to be a valid PDF document.",
            )
        return "application/pdf"

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported file format. Only JPG, JPEG, PNG, and PDF files are permitted.",
    )


async def _validate_and_read_upload(upload_file: UploadFile) -> tuple[str, str, str, bytes, str]:
    """Validate uploaded timetable file type, magic bytes, and size limit."""
    settings = get_settings()
    if not upload_file or not upload_file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select a timetable file to upload.",
        )

    sanitized_name = _sanitize_filename(upload_file.filename)
    extension = Path(sanitized_name).suffix.lower()

    if extension not in ALLOWED_TIMETABLE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Allowed formats are JPG, JPEG, PNG, and PDF.",
        )

    allowed_mimes = ALLOWED_TIMETABLE_EXTENSIONS[extension]
    declared_mime = (upload_file.content_type or "").lower()
    if declared_mime and declared_mime not in allowed_mimes and declared_mime != "application/octet-stream":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content type does not match the selected file extension.",
        )

    max_bytes = settings.max_upload_size_bytes
    chunks: list[bytes] = []
    total_size = 0
    chunk_size = 1024 * 256

    while True:
        chunk = await upload_file.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds the maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
            )
        chunks.append(chunk)

    if total_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )

    raw_bytes = b"".join(chunks)
    verified_mime = _verify_magic_bytes(raw_bytes, extension)
    checksum = hashlib.sha256(raw_bytes).hexdigest()
    return sanitized_name, extension, verified_mime, raw_bytes, checksum


def detect_recipients(
    db: Session,
    *,
    academic_year_id: int,
    semester_id: Optional[int] = None,
    department_id: int,
    class_id: int,
    section_id: int,
) -> RecipientDetectionResponse:
    """Detect distinct active teachers assigned to the given academic class and section."""
    academic_year, semester, department, academic_class, section = validate_academic_scope(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
    )

    assignments = list(
        db.execute(
            select(TeacherAssignment)
            .options(joinedload(TeacherAssignment.teacher))
            .join(TeacherProfile, TeacherAssignment.teacher_id == TeacherProfile.id)
            .where(
                TeacherAssignment.academic_year_id == academic_year.id,
                TeacherAssignment.semester_id == semester.id,
                TeacherAssignment.class_id == academic_class.id,
                TeacherAssignment.section_id == section.id,
                TeacherProfile.is_active.is_(True),
            )
            .order_by(TeacherProfile.full_name.asc(), TeacherAssignment.subject_name.asc())
        )
        .scalars()
        .all()
    )

    grouped: dict[int, RecipientTeacherOut] = {}
    for assignment in assignments:
        teacher = assignment.teacher
        if teacher.id not in grouped:
            grouped[teacher.id] = RecipientTeacherOut(
                teacher_id=teacher.id,
                teacher_code=teacher.teacher_code,
                full_name=teacher.full_name,
                email=teacher.email,
                designation=teacher.designation,
                subjects=[],
            )
        if assignment.subject_name not in grouped[teacher.id].subjects:
            grouped[teacher.id].subjects.append(assignment.subject_name)

    recipients = list(grouped.values())
    return RecipientDetectionResponse(
        academic_year_id=academic_year.id,
        academic_year_label=academic_year.label,
        semester_id=semester.id,
        semester_name=semester.name,
        department_id=department.id,
        department_name=department.name,
        class_id=academic_class.id,
        class_name=academic_class.name,
        section_id=section.id,
        section_name=section.name,
        recipient_count=len(recipients),
        recipients=recipients,
    )


def _serialize_version(version: TimetableVersion) -> TimetableVersionOut:
    """Serialize a TimetableVersion ORM row into API response schema."""
    return TimetableVersionOut(
        id=version.id,
        timetable_id=version.timetable_id,
        version_number=version.version_number,
        file_name=version.file_name,
        mime_type=version.mime_type,
        file_size_bytes=version.file_size_bytes,
        file_checksum=version.file_checksum,
        notes=version.notes,
        publication_status=version.publication_status,
        is_latest=version.is_latest,
        verification_status=version.verification_status,
        hod_approved=version.hod_approved,
        verified_at=version.verified_at,
        extraction_metadata=version.extraction_metadata,
        verification_report=version.verification_report,
        published_by_name=version.published_by.full_name if version.published_by else "HOD",
        published_at=version.published_at,
        file_url=f"/api/v1/timetables/versions/{version.id}/file",
        recipient_count=len(version.recipients),
        recipients=[
            TimetableRecipientRecordOut(
                teacher_id=rec.teacher_id,
                teacher_code=rec.teacher.teacher_code,
                full_name=rec.teacher.full_name,
                email=rec.teacher.email,
                delivery_status=rec.delivery_status,
                notified_at=rec.notified_at,
            )
            for rec in sorted(version.recipients, key=lambda item: item.teacher.full_name)
        ],
        entries=[
            TimetableEntryOut(
                id=e.id,
                sort_order=e.sort_order,
                day_of_week=e.day_of_week,
                period_number=e.period_number,
                period_range=e.period_range,
                start_time=e.start_time,
                end_time=e.end_time,
                subject_name=e.subject_name,
                subject_code=e.subject_code,
                teacher_name=e.teacher_name,
                teacher_id=e.teacher_id,
                batch=e.batch,
                room=e.room,
                session_group=e.session_group,
                activity_type=e.activity_type,  # type: ignore[arg-type]
                room_confirmed=e.room_confirmed,
                notes=e.notes,
                confidence_status=e.confidence_status,  # type: ignore[arg-type]
                needs_manual_review=e.needs_manual_review,
                review_reason=e.review_reason,
                row_issues=[],
            )
            for e in sorted(version.entries, key=_entry_chronological_key)
        ],
    )


def _serialize_timetable(timetable: Timetable) -> TimetableSummaryOut:
    """Serialize a Timetable with its sorted version history."""
    sorted_versions = sorted(timetable.versions, key=lambda v: v.version_number, reverse=True)
    latest = sorted_versions[0]
    return TimetableSummaryOut(
        id=timetable.id,
        academic_year_id=timetable.academic_year_id,
        academic_year_label=timetable.academic_year.label,
        semester_id=timetable.semester_id,
        semester_name=timetable.semester.name,
        department_id=timetable.department_id,
        department_name=timetable.department.name,
        department_code=timetable.department.code,
        class_id=timetable.class_id,
        class_name=timetable.academic_class.name,
        section_id=timetable.section_id,
        section_name=timetable.section.name,
        status=timetable.status,
        latest_version_number=latest.version_number,
        latest_published_at=latest.published_at,
        latest_file_name=latest.file_name,
        latest_mime_type=latest.mime_type,
        latest_file_url=f"/api/v1/timetables/versions/{latest.id}/file",
        latest_verification_status=latest.verification_status,
        latest_recipient_count=len(latest.recipients),
        versions=[_serialize_version(v) for v in sorted_versions],
    )


def _load_timetable_for_response(db: Session, timetable_id: int) -> Timetable:
    """Load a timetable with all relations needed for response serialization."""
    db.expire_all()
    timetable = (
        db.execute(
            select(Timetable)
            .execution_options(populate_existing=True)
            .options(
                joinedload(Timetable.academic_year),
                joinedload(Timetable.semester),
                joinedload(Timetable.department),
                joinedload(Timetable.academic_class),
                joinedload(Timetable.section),
                joinedload(Timetable.versions).joinedload(TimetableVersion.published_by),
                joinedload(Timetable.versions)
                .joinedload(TimetableVersion.recipients)
                .joinedload(TimetableRecipient.teacher),
                joinedload(Timetable.versions).joinedload(TimetableVersion.entries),
            )
            .where(Timetable.id == timetable_id)
        )
        .unique()
        .scalar_one()
    )
    return timetable


async def extract_and_validate_timetable(
    db: Session,
    *,
    current_user: User,
    academic_year_id: int,
    semester_id: Optional[int] = None,
    department_id: int,
    class_id: int,
    section_id: int,
    upload_file: UploadFile,
) -> TimetableExtractionResponse:
    """
    Validate file and academic scope, extract structured slots using Gemini AI,
    and run deterministic backend validation without publishing.
    """
    if current_user.department_id is not None and current_user.department_id != department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only authorized to verify timetables for your assigned department.",
        )

    validate_academic_scope(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
    )

    sanitized_name, _extension, verified_mime, raw_bytes, _checksum = await _validate_and_read_upload(upload_file)

    try:
        metadata, raw_entries = await anyio.to_thread.run_sync(
            lambda: extract_timetable_with_gemini(
                file_bytes=raw_bytes,
                mime_type=verified_mime,
            )
        )
    except GeminiExtractionError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc

    validated_entries, report, resolved_mappings = validate_timetable_entries(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        entries=raw_entries,
        subject_staff_mappings=metadata.subject_staff_mappings,
    )
    metadata.subject_staff_mappings = resolved_mappings

    return TimetableExtractionResponse(
        file_name=sanitized_name,
        mime_type=verified_mime,
        file_size_bytes=len(raw_bytes),
        extraction_metadata=metadata,
        entries=validated_entries,
        verification_report=report,
    )


def _entries_fingerprint(entries: list[TimetableEntryOut] | list[TimetableEntry]) -> str:
    canonical = [
        (
            e.day_of_week,
            e.period_number,
            e.period_range or "",
            e.start_time,
            e.end_time,
            e.subject_name,
            e.teacher_name,
            e.batch or "",
            e.room or "",
            e.activity_type,
        )
        for e in sorted(entries, key=lambda x: x.sort_order)
    ]
    return json.dumps(canonical, sort_keys=True)


async def publish_timetable(
    db: Session,
    *,
    current_user: User,
    academic_year_id: int,
    semester_id: Optional[int] = None,
    department_id: int,
    class_id: int,
    section_id: int,
    upload_file: UploadFile,
    entries_json: str,
    hod_approved: bool,
    notes: Optional[str] = None,
    extraction_metadata_json: Optional[str] = None,
) -> TimetablePublishResponse:
    """
    Deterministically verify HOD-approved structured timetable entries, store original file,
    preserve previous versions, save structured entries & verification report, and notify
    assigned teacher recipients inside an atomic transaction.
    """
    settings = get_settings()

    if current_user.department_id is not None and current_user.department_id != department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only authorized to publish timetables for your assigned department.",
        )

    if not hod_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="HOD approval is required before publishing the timetable.",
        )

    try:
        parsed_entries = TypeAdapter(list[TimetableEntryInput]).validate_json(entries_json)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Structured timetable entries payload is invalid.",
        ) from exc

    extraction_metadata: Optional[dict] = None
    parsed_mappings = []
    if extraction_metadata_json and extraction_metadata_json.strip():
        try:
            meta_obj = ExtractionMetadataOut.model_validate_json(extraction_metadata_json)
            parsed_mappings = meta_obj.subject_staff_mappings
            extraction_metadata = meta_obj.model_dump(mode="json")
        except (ValidationError, ValueError):
            extraction_metadata = None

    recipient_info = detect_recipients(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
    )
    resolved_semester_id = recipient_info.semester_id

    validated_entries, report, resolved_mappings = validate_timetable_entries(
        db,
        academic_year_id=academic_year_id,
        semester_id=resolved_semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        entries=parsed_entries,
        subject_staff_mappings=parsed_mappings,
    )
    if extraction_metadata is not None:
        extraction_metadata["subject_staff_mappings"] = [
            m.model_dump(mode="json") for m in resolved_mappings
        ]

    if report.verification_status == "blocked":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=report.summary,
        )

    if report.verification_status != "verified" or not report.can_publish:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=report.summary,
        )

    sanitized_name, extension, verified_mime, raw_bytes, checksum = await _validate_and_read_upload(upload_file)

    stored_filename = f"{uuid4().hex}{extension}"
    target_path = settings.upload_path / stored_filename
    written_to_disk = False

    try:
        existing_timetable = (
            db.execute(
                select(Timetable)
                .options(
                    joinedload(Timetable.versions).joinedload(TimetableVersion.entries)
                )
                .where(
                    Timetable.academic_year_id == academic_year_id,
                    Timetable.semester_id == resolved_semester_id,
                    Timetable.department_id == department_id,
                    Timetable.class_id == class_id,
                    Timetable.section_id == section_id,
                )
            )
            .unique()
            .scalar_one_or_none()
        )

        if existing_timetable and existing_timetable.versions:
            latest_existing = max(existing_timetable.versions, key=lambda v: v.version_number)
            if (
                latest_existing.file_checksum == checksum
                and _entries_fingerprint(latest_existing.entries) == _entries_fingerprint(validated_entries)
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"This exact timetable file and schedule is already published as the latest version "
                        f"(v{latest_existing.version_number}) for {recipient_info.class_name} - "
                        f"{recipient_info.section_name}."
                    ),
                )

        # Write original uploaded file to configured storage directory
        target_path.write_bytes(raw_bytes)
        written_to_disk = True

        if existing_timetable is None:
            existing_timetable = Timetable(
                academic_year_id=academic_year_id,
                semester_id=resolved_semester_id,
                department_id=department_id,
                class_id=class_id,
                section_id=section_id,
                status="published",
                created_by_id=current_user.id,
            )
            db.add(existing_timetable)
            db.flush()
            next_version_number = 1
        else:
            for prev_version in existing_timetable.versions:
                prev_version.is_latest = False
            max_ver = max((v.version_number for v in existing_timetable.versions), default=0)
            next_version_number = max_ver + 1

        now_utc = datetime.now(timezone.utc)
        new_version = TimetableVersion(
            timetable_id=existing_timetable.id,
            version_number=next_version_number,
            file_name=sanitized_name,
            stored_filename=stored_filename,
            file_path=str(target_path),
            mime_type=verified_mime,
            file_size_bytes=len(raw_bytes),
            file_checksum=checksum,
            notes=notes.strip() if notes and notes.strip() else None,
            publication_status="published",
            is_latest=True,
            verification_status=report.verification_status,
            hod_approved=True,
            verified_at=now_utc,
            extraction_metadata=extraction_metadata,
            verification_report=report.model_dump(mode="json"),
            published_by_id=current_user.id,
        )
        db.add(new_version)
        db.flush()

        sorted_validated = sorted(validated_entries, key=_entry_chronological_key)
        for idx, entry in enumerate(sorted_validated):
            db.add(
                TimetableEntry(
                    timetable_version_id=new_version.id,
                    sort_order=idx,
                    day_of_week=entry.day_of_week,
                    period_number=entry.period_number,
                    period_range=entry.period_range,
                    start_time=entry.start_time,
                    end_time=entry.end_time,
                    subject_name=entry.subject_name,
                    subject_code=entry.subject_code,
                    teacher_name=entry.teacher_name,
                    teacher_id=entry.teacher_id,
                    batch=entry.batch,
                    room=entry.room,
                    session_group=entry.session_group,
                    activity_type=entry.activity_type,
                    room_confirmed=entry.room_confirmed,
                    notes=entry.notes,
                    confidence_status=entry.confidence_status,
                    needs_manual_review=entry.needs_manual_review,
                    review_reason=entry.review_reason,
                )
            )

        existing_timetable.current_version_id = new_version.id
        existing_timetable.status = "published"

        for rec in recipient_info.recipients:
            db.add(
                TimetableRecipient(
                    timetable_version_id=new_version.id,
                    teacher_id=rec.teacher_id,
                    delivery_status="delivered",
                )
            )

        teacher_rows = list(
            db.execute(
                select(TeacherProfile).where(
                    TeacherProfile.id.in_([rec.teacher_id for rec in recipient_info.recipients]),
                    TeacherProfile.user_id.is_not(None),
                )
            )
            .scalars()
            .all()
        )
        if teacher_rows:
            create_in_app_notifications(
                db,
                recipient_user_ids=[int(t.user_id) for t in teacher_rows if t.user_id is not None],
                sender_user_id=current_user.id,
                notification_type="hod_announcement",
                title=f"Timetable Published (v{next_version_number})",
                message=(
                    f"HOD {current_user.full_name} published timetable v{next_version_number} for "
                    f"{recipient_info.class_name} ({recipient_info.section_name})."
                ),
                related_entity_type="timetable_version",
                related_record_id=new_version.id,
            )

        record_activity(
            db,
            actor_id=current_user.id,
            action="timetable_published",
            entity_type="timetable_version",
            entity_id=new_version.id,
            summary=(
                f"Verified & published timetable v{next_version_number} for "
                f"{recipient_info.class_name} ({recipient_info.section_name}) — "
                f"{len(validated_entries)} slot(s), {recipient_info.recipient_count} teacher recipient(s)."
            ),
            details={
                "timetable_id": existing_timetable.id,
                "version_number": next_version_number,
                "recipient_count": recipient_info.recipient_count,
                "verification_status": report.verification_status,
                "entry_count": len(validated_entries),
                "file_name": sanitized_name,
            },
        )

        db.commit()
    except HTTPException:
        db.rollback()
        if written_to_disk and target_path.exists():
            target_path.unlink(missing_ok=True)
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        if written_to_disk and target_path.exists():
            target_path.unlink(missing_ok=True)
        logger.exception("Database error while publishing timetable: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to publish timetable due to a database error. No partial changes were saved.",
        ) from exc
    except Exception as exc:
        db.rollback()
        if written_to_disk and target_path.exists():
            target_path.unlink(missing_ok=True)
        logger.exception("Unexpected error while publishing timetable: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to publish timetable. Please try again.",
        ) from exc

    loaded = _load_timetable_for_response(db, existing_timetable.id)
    serialized = _serialize_timetable(loaded)
    published_ver = next(v for v in serialized.versions if v.version_number == next_version_number)
    return TimetablePublishResponse(
        message=(
            f"Verified timetable v{next_version_number} published for {recipient_info.class_name} - "
            f"{recipient_info.section_name}."
        ),
        timetable=serialized,
        published_version=published_ver,
        recipient_count=recipient_info.recipient_count,
    )


def list_timetables(
    db: Session,
    *,
    department_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
) -> list[TimetableSummaryOut]:
    """Return published timetables with preserved version histories."""
    stmt = (
        select(Timetable)
        .options(
            joinedload(Timetable.academic_year),
            joinedload(Timetable.semester),
            joinedload(Timetable.department),
            joinedload(Timetable.academic_class),
            joinedload(Timetable.section),
            joinedload(Timetable.versions).joinedload(TimetableVersion.published_by),
            joinedload(Timetable.versions)
            .joinedload(TimetableVersion.recipients)
            .joinedload(TimetableRecipient.teacher),
            joinedload(Timetable.versions).joinedload(TimetableVersion.entries),
        )
        .where(Timetable.status == "published")
        .order_by(Timetable.updated_at.desc(), Timetable.id.desc())
    )

    if department_id is not None:
        stmt = stmt.where(Timetable.department_id == department_id)
    if academic_year_id is not None:
        stmt = stmt.where(Timetable.academic_year_id == academic_year_id)
    if semester_id is not None:
        stmt = stmt.where(Timetable.semester_id == semester_id)

    rows = list(db.execute(stmt).unique().scalars().all())
    return [_serialize_timetable(row) for row in rows if row.versions]


def get_version_file(db: Session, version_id: int, department_id: Optional[int] = None) -> tuple[Path, str, str]:
    """Resolve and authorize a timetable version file on disk."""
    settings = get_settings()
    version = (
        db.execute(
            select(TimetableVersion)
            .options(joinedload(TimetableVersion.timetable))
            .where(TimetableVersion.id == version_id)
        )
        .scalar_one_or_none()
    )
    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested timetable version was not found.",
        )

    if department_id is not None and version.timetable.department_id != department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this timetable file.",
        )

    file_path = (settings.upload_path / version.stored_filename).resolve()
    upload_root = settings.upload_path.resolve()
    if not str(file_path).startswith(str(upload_root)) or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Timetable file could not be located in storage.",
        )

    return file_path, version.mime_type, version.file_name
