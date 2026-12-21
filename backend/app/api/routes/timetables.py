"""Timetable extraction, validation, recipient detection, publishing, and file routes."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_hod
from app.core.database import get_db
from app.schemas.timetable import (
    ExtractionJobStatusResponse,
    RecipientDetectionResponse,
    TimetableExtractionResponse,
    TimetablePublishResponse,
    TimetableSummaryOut,
    TimetableValidationRequest,
    TimetableValidationResponse,
)
from app.services.extraction_job_service import (
    cancel_extraction_job,
    create_extraction_job,
    get_extraction_job_status,
)
from app.services.timetable_service import (
    detect_recipients,
    extract_and_validate_timetable,
    get_version_file,
    list_timetables,
    publish_timetable,
)
from app.services.timetable_validator import validate_timetable_entries

router = APIRouter(prefix="/timetables", tags=["Timetables"])


@router.get("/recipients", response_model=RecipientDetectionResponse)
def get_recipients(
    academic_year_id: int = Query(..., gt=0),
    semester_id: Optional[int] = Query(default=None, gt=0),
    department_id: int = Query(..., gt=0),
    class_id: int = Query(..., gt=0),
    section_id: int = Query(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> RecipientDetectionResponse:
    """Detect distinct assigned faculty recipients for a selected class and section."""
    _ = auth
    return detect_recipients(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
    )


@router.post(
    "/extraction-jobs",
    response_model=ExtractionJobStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_extraction_job(
    academic_year_id: int = Form(..., gt=0),
    semester_id: Optional[int] = Form(default=None, gt=0),
    department_id: int = Form(..., gt=0),
    class_id: int = Form(..., gt=0),
    section_id: int = Form(..., gt=0),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> ExtractionJobStatusResponse:
    """Validate uploaded timetable, create a persisted background extraction job, and return its ID immediately."""
    return await create_extraction_job(
        db,
        current_user=auth.user,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        upload_file=file,
    )


@router.get("/extraction-jobs/{job_id}", response_model=ExtractionJobStatusResponse)
def poll_extraction_job(
    job_id: str,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> ExtractionJobStatusResponse:
    """Return live status, progress message, error details, or completed result for an extraction job."""
    return get_extraction_job_status(
        db,
        job_id=job_id,
        current_user=auth.user,
    )


@router.post("/extraction-jobs/{job_id}/cancel", response_model=ExtractionJobStatusResponse)
def cancel_extraction(
    job_id: str,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> ExtractionJobStatusResponse:
    """Cancel an in-flight extraction job."""
    return cancel_extraction_job(
        db,
        job_id=job_id,
        current_user=auth.user,
    )


@router.post("/extract", response_model=TimetableExtractionResponse)
async def extract_timetable(
    academic_year_id: int = Form(..., gt=0),
    semester_id: Optional[int] = Form(default=None, gt=0),
    department_id: int = Form(..., gt=0),
    class_id: int = Form(..., gt=0),
    section_id: int = Form(..., gt=0),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TimetableExtractionResponse:
    """Read an uploaded timetable image/PDF via Gemini AI and run deterministic validation."""
    return await extract_and_validate_timetable(
        db,
        current_user=auth.user,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        upload_file=file,
    )


@router.post("/validate", response_model=TimetableValidationResponse)
def validate_timetable(
    payload: TimetableValidationRequest,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TimetableValidationResponse:
    """Deterministically validate HOD-edited structured timetable rows against PostgreSQL."""
    if auth.user.department_id is not None and auth.user.department_id != payload.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only authorized to validate timetables for your assigned department.",
        )

    validated_entries, report, resolved_mappings = validate_timetable_entries(
        db,
        academic_year_id=payload.academic_year_id,
        semester_id=payload.semester_id,
        department_id=payload.department_id,
        class_id=payload.class_id,
        section_id=payload.section_id,
        entries=payload.entries,
        subject_staff_mappings=payload.subject_staff_mappings,
    )
    return TimetableValidationResponse(
        entries=validated_entries,
        subject_staff_mappings=resolved_mappings,
        verification_report=report,
    )


@router.post("/publish", response_model=TimetablePublishResponse)
async def publish(
    academic_year_id: int = Form(..., gt=0),
    semester_id: Optional[int] = Form(default=None, gt=0),
    department_id: int = Form(..., gt=0),
    class_id: int = Form(..., gt=0),
    section_id: int = Form(..., gt=0),
    entries_json: str = Form(...),
    hod_approved: bool = Form(...),
    notes: Optional[str] = Form(default=None, max_length=500),
    extraction_metadata_json: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TimetablePublishResponse:
    """Verify HOD-approved timetable, store original file + structured slots + report, and publish."""
    return await publish_timetable(
        db,
        current_user=auth.user,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        class_id=class_id,
        section_id=section_id,
        upload_file=file,
        entries_json=entries_json,
        hod_approved=hod_approved,
        notes=notes,
        extraction_metadata_json=extraction_metadata_json,
    )


@router.get("", response_model=list[TimetableSummaryOut])
def get_timetables(
    academic_year_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    department_id: Optional[int] = Query(default=None),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> list[TimetableSummaryOut]:
    """List published timetables and their preserved version histories."""
    scoped_department = department_id if department_id is not None else auth.user.department_id
    return list_timetables(
        db,
        department_id=scoped_department,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
    )


@router.get("/versions/{version_id}/file")
def download_version_file(
    version_id: int,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Stream an authenticated timetable file by version ID."""
    file_path, mime_type, original_name = get_version_file(
        db,
        version_id=version_id,
        department_id=auth.user.department_id,
    )
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=original_name,
        headers={"Content-Disposition": f'inline; filename="{original_name}"'},
    )
