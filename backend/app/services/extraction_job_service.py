"""Asynchronous background extraction job orchestration with PostgreSQL persistence."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.timetable import ExtractionJob
from app.models.user import User
from app.schemas.timetable import (
    ExtractionJobStatusResponse,
    TimetableExtractionResponse,
)
from app.services.academic_service import validate_academic_scope
from app.services.gemini_timetable_service import (
    GeminiExtractionError,
    extract_timetable_with_gemini,
)
from app.services.timetable_service import _validate_and_read_upload
from app.services.timetable_validator import validate_timetable_entries

logger = logging.getLogger("class_sphere.extraction_jobs")

ACTIVE_JOB_STATUSES = ("pending", "preprocessing", "extracting", "validating")

_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="class-sphere-extract")


def _serialize_job(job: ExtractionJob) -> ExtractionJobStatusResponse:
    result_obj = None
    if job.status == "completed" and job.result_payload:
        result_obj = TimetableExtractionResponse.model_validate(job.result_payload)

    return ExtractionJobStatusResponse(
        job_id=job.id,
        status=job.status,  # type: ignore[arg-type]
        status_message=job.status_message,
        file_name=job.file_name,
        attempts=job.attempts,
        model_used=job.model_used,
        failure_category=job.failure_category,
        error_detail=job.error_detail,
        created_at=job.created_at,
        updated_at=job.updated_at,
        completed_at=job.completed_at,
        result=result_obj,
    )


def _cleanup_temp_file(temp_filename: str) -> None:
    try:
        temp_path = get_settings().extraction_temp_path / temp_filename
        if temp_path.is_file():
            temp_path.unlink(missing_ok=True)
    except Exception:
        logger.debug("Could not remove temp extraction file %s", temp_filename)


def _is_job_cancelled(job_id: str) -> bool:
    with SessionLocal() as db:
        status_val = db.execute(
            select(ExtractionJob.status).where(ExtractionJob.id == job_id)
        ).scalar_one_or_none()
        return status_val is None or status_val == "cancelled"


def _run_extraction_job(job_id: str) -> None:
    """Execute image preprocessing, Gemini extraction, and deterministic validation in a worker thread."""
    settings = get_settings()
    temp_filename = ""

    try:
        with SessionLocal() as db:
            job = db.get(ExtractionJob, job_id)
            if not job or job.status == "cancelled":
                return

            temp_filename = job.stored_temp_filename
            temp_file = settings.extraction_temp_path / temp_filename
            if not temp_file.is_file():
                job.status = "failed"
                job.failure_category = "service_unavailable"
                job.status_message = "Extraction failed: temporary uploaded file is missing."
                job.error_detail = (
                    "The uploaded file was no longer available after restart. Please retry extraction."
                )
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            raw_bytes = temp_file.read_bytes()
            mime_type = job.mime_type
            file_name = job.file_name
            file_size = job.file_size_bytes
            scope = {
                "academic_year_id": job.academic_year_id,
                "semester_id": job.semester_id,
                "department_id": job.department_id,
                "class_id": job.class_id,
                "section_id": job.section_id,
            }

            job.status = "preprocessing"
            job.status_message = "Optimizing uploaded file for AI vision reading..."
            db.commit()

        def on_attempt(attempt_num: int, model_name: str) -> None:
            with SessionLocal() as step_db:
                step_job = step_db.get(ExtractionJob, job_id)
                if step_job and step_job.status != "cancelled":
                    step_job.status = "extracting"
                    step_job.attempts = attempt_num
                    step_job.model_used = model_name
                    step_job.status_message = (
                        f"Reading timetable structure with Gemini AI ({model_name}, attempt {attempt_num})..."
                    )
                    step_db.commit()

        metadata, raw_entries = extract_timetable_with_gemini(
            file_bytes=raw_bytes,
            mime_type=mime_type,
            on_attempt=on_attempt,
            cancel_check=lambda: _is_job_cancelled(job_id),
        )

        if _is_job_cancelled(job_id):
            _cleanup_temp_file(temp_filename)
            return

        with SessionLocal() as db:
            job = db.get(ExtractionJob, job_id)
            if not job or job.status == "cancelled":
                _cleanup_temp_file(temp_filename)
                return

            job.status = "validating"
            job.model_used = metadata.model
            job.status_message = "Running deterministic schedule & faculty conflict validation..."
            db.commit()

            validated_entries, report, resolved_mappings = validate_timetable_entries(
                db,
                academic_year_id=scope["academic_year_id"],
                semester_id=scope["semester_id"],
                department_id=scope["department_id"],
                class_id=scope["class_id"],
                section_id=scope["section_id"],
                entries=raw_entries,
                subject_staff_mappings=metadata.subject_staff_mappings,
            )
            metadata.subject_staff_mappings = resolved_mappings

            result_payload = TimetableExtractionResponse(
                file_name=file_name,
                mime_type=mime_type,
                file_size_bytes=file_size,
                extraction_metadata=metadata,
                entries=validated_entries,
                verification_report=report,
            ).model_dump(mode="json")

            job.status = "completed"
            job.status_message = "Extraction and deterministic verification complete."
            job.result_payload = result_payload
            job.failure_category = None
            job.error_detail = None
            job.completed_at = datetime.now(timezone.utc)
            db.commit()

        _cleanup_temp_file(temp_filename)
    except GeminiExtractionError as exc:
        logger.warning("Extraction job %s failed (%s): %s", job_id, exc.category, exc.message)
        with SessionLocal() as db:
            job = db.get(ExtractionJob, job_id)
            if job and job.status != "cancelled":
                job.status = "failed"
                job.failure_category = exc.category
                job.status_message = f"Extraction failed ({exc.category.replace('_', ' ')})."
                job.error_detail = exc.message
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
        if temp_filename:
            _cleanup_temp_file(temp_filename)
    except Exception as exc:
        logger.exception("Unexpected error in extraction job %s: %s", job_id, exc)
        with SessionLocal() as db:
            job = db.get(ExtractionJob, job_id)
            if job and job.status != "cancelled":
                job.status = "failed"
                job.failure_category = "internal_error"
                job.status_message = "Extraction failed due to an unexpected server error."
                job.error_detail = "An unexpected server error occurred during extraction. Please retry."
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
        if temp_filename:
            _cleanup_temp_file(temp_filename)


async def create_extraction_job(
    db: Session,
    *,
    current_user: User,
    academic_year_id: int,
    semester_id: Optional[int] = None,
    department_id: int,
    class_id: int,
    section_id: int,
    upload_file: UploadFile,
) -> ExtractionJobStatusResponse:
    """
    Validate file and scope, deduplicate identical active jobs, persist ExtractionJob
    in PostgreSQL, queue background worker execution, and return job status immediately.
    """
    if current_user.department_id is not None and current_user.department_id != department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only authorized to verify timetables for your assigned department.",
        )

    _yr, resolved_sem, _dept, _cls, _sec = validate_academic_scope(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
    )
    resolved_semester_id = resolved_sem.id

    sanitized_name, extension, verified_mime, raw_bytes, checksum = await _validate_and_read_upload(upload_file)

    # Deduplicate repeated clicks while an identical job is already in flight
    existing_active = (
        db.execute(
            select(ExtractionJob)
            .where(
                ExtractionJob.created_by_id == current_user.id,
                ExtractionJob.academic_year_id == academic_year_id,
                ExtractionJob.semester_id == resolved_semester_id,
                ExtractionJob.department_id == department_id,
                ExtractionJob.class_id == class_id,
                ExtractionJob.section_id == section_id,
                ExtractionJob.file_checksum == checksum,
                ExtractionJob.status.in_(ACTIVE_JOB_STATUSES),
            )
            .order_by(ExtractionJob.created_at.desc())
        )
        .scalars()
        .first()
    )
    if existing_active:
        return _serialize_job(existing_active)

    job_id = str(uuid4())
    temp_filename = f"{job_id}{extension}"
    temp_path = get_settings().extraction_temp_path / temp_filename
    temp_path.write_bytes(raw_bytes)

    job = ExtractionJob(
        id=job_id,
        created_by_id=current_user.id,
        academic_year_id=academic_year_id,
        semester_id=resolved_semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        file_name=sanitized_name,
        stored_temp_filename=temp_filename,
        mime_type=verified_mime,
        file_size_bytes=len(raw_bytes),
        file_checksum=checksum,
        status="pending",
        status_message="Queued timetable extraction job...",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    _executor.submit(_run_extraction_job, job.id)
    return _serialize_job(job)


def get_extraction_job_status(
    db: Session,
    *,
    job_id: str,
    current_user: User,
) -> ExtractionJobStatusResponse:
    """Retrieve persisted extraction job status and result when completed."""
    job = db.get(ExtractionJob, job_id)
    if not job or job.created_by_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Extraction job was not found.",
        )
    return _serialize_job(job)


def cancel_extraction_job(
    db: Session,
    *,
    job_id: str,
    current_user: User,
) -> ExtractionJobStatusResponse:
    """Cancel an in-flight extraction job."""
    job = db.get(ExtractionJob, job_id)
    if not job or job.created_by_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Extraction job was not found.",
        )

    if job.status in ACTIVE_JOB_STATUSES:
        job.status = "cancelled"
        job.failure_category = "cancelled"
        job.status_message = "Extraction cancelled by HOD."
        job.error_detail = "Extraction was cancelled before completion."
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(job)
        _cleanup_temp_file(job.stored_temp_filename)

    return _serialize_job(job)


def recover_interrupted_jobs_on_startup() -> None:
    """Resume any extraction jobs interrupted by a server restart when temp files exist."""
    try:
        settings = get_settings()
        with SessionLocal() as db:
            stuck_jobs = list(
                db.execute(
                    select(ExtractionJob).where(
                        ExtractionJob.status.in_(ACTIVE_JOB_STATUSES)
                    )
                )
                .scalars()
                .all()
            )
            for job in stuck_jobs:
                temp_file = Path(settings.extraction_temp_path) / job.stored_temp_filename
                if temp_file.is_file():
                    job.status = "pending"
                    job.status_message = "Resuming extraction job after server restart..."
                    db.commit()
                    _executor.submit(_run_extraction_job, job.id)
                else:
                    job.status = "failed"
                    job.failure_category = "service_unavailable"
                    job.status_message = "Server restarted during extraction."
                    job.error_detail = (
                        "Server restarted while extraction was running. Please click Retry Extraction."
                    )
                    job.completed_at = datetime.now(timezone.utc)
                    db.commit()
    except Exception as exc:
        logger.warning("Startup extraction job recovery skipped: %s", exc)
