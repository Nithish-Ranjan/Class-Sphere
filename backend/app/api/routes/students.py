"""Student registration (HOD) and student self-service biometric consent/enrollment routes."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Path as ApiPath, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_hod, require_student
from app.core.database import get_db
from app.models.student import StudentProfile
from app.schemas.activity_demo import ActivityComparisonResponse, SimulatedGenerateResponse
from app.schemas.student import (
    FaceEnrollmentResponse,
    StudentBulkImportRequest,
    StudentConsentRequest,
    StudentCreateRequest,
    StudentDeleteResponse,
    StudentListResponse,
    StudentManagementActionResponse,
    StudentProfileOut,
    StudentReassignRequest,
    StudentStatusUpdateRequest,
    StudentUpdateRequest,
)
from app.schemas.student_portal import StudentActivityResponse, StudentDashboardResponse
from app.services.student_portal_service import (
    get_student_activity_comparison,
    get_student_activity_view,
    get_student_dashboard,
    reset_demo_activities_for_student,
    seed_demo_activities_for_student,
)
from app.services.student_service import (
    _serialize_student,
    bulk_import_students,
    create_student_account,
    enroll_student_face,
    get_student_detail,
    list_students,
    permanently_delete_student,
    reassign_student_section,
    remove_student_from_class,
    update_student_account_status,
    update_student_consent,
    update_student_profile,
)

router = APIRouter(prefix="/students", tags=["Students & Biometric Enrollment"])


@router.post("", response_model=StudentProfileOut, status_code=status.HTTP_201_CREATED)
def register_student(
    payload: StudentCreateRequest,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """Create a student account linked to existing class and section records (HOD only)."""
    return create_student_account(db, actor_user=auth.user, payload=payload)


@router.post("/bulk", response_model=StudentListResponse, status_code=status.HTTP_201_CREATED)
def import_students_bulk(
    payload: StudentBulkImportRequest,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentListResponse:
    """Atomically import student accounts within the HOD's department."""
    return bulk_import_students(db, actor_user=auth.user, payload=payload)


@router.get("", response_model=StudentListResponse)
def get_students(
    department_id: Optional[int] = Query(default=None),
    class_id: Optional[int] = Query(default=None),
    section_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentListResponse:
    """List students with enrollment and consent status (HOD only)."""
    scoped_dept = department_id if department_id is not None else auth.user.department_id
    return list_students(
        db,
        department_id=scoped_dept,
        class_id=class_id,
        section_id=section_id,
        search=search,
    )


@router.get("/me", response_model=StudentProfileOut)
def get_my_student_profile(
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
) -> StudentProfileOut:
    """Return the signed-in student's profile, consent, and face enrollment status."""
    _auth, student = student_ctx
    return _serialize_student(student)


@router.post("/me/consent", response_model=StudentProfileOut)
def set_my_consent(
    payload: StudentConsentRequest,
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """Grant or withdraw biometric face enrollment consent (deletes stored embedding if withdrawn)."""
    _auth, student = student_ctx
    return update_student_consent(
        db,
        student=student,
        consent_given=payload.consent_given,
        manual_attendance_only=payload.manual_attendance_only,
    )


@router.post("/me/enroll-face", response_model=FaceEnrollmentResponse)
async def upload_my_reference_face(
    file: UploadFile = File(...),
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> FaceEnrollmentResponse:
    """Validate and enroll the signed-in student's reference face photo via local CPU YOLO+ArcFace."""
    _auth, student = student_ctx
    return await enroll_student_face(db, student=student, upload_file=file)


@router.get("/me/dashboard", response_model=StudentDashboardResponse)
def get_my_student_dashboard(
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentDashboardResponse:
    """Return minimalistic Student Dashboard summary (profile, today's timetable, attendance, notifications, highlights)."""
    _auth, student = student_ctx
    return get_student_dashboard(db, student=student)


@router.get("/me/activity", response_model=StudentActivityResponse)
def get_my_student_activity(
    category: Optional[str] = Query(default=None, max_length=50),
    subject_name: Optional[str] = Query(default=None, max_length=120),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentActivityResponse:
    """Return student-scoped Student Activity view (DEMO DATA clearly labeled and separated from genuine records)."""
    _auth, student = student_ctx
    return get_student_activity_view(
        db,
        student=student,
        category=category,
        subject_name=subject_name,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/me/activity-comparison", response_model=ActivityComparisonResponse)
def get_my_activity_comparison(
    category: Optional[str] = Query(default=None, max_length=50),
    subject_name: Optional[str] = Query(default=None, max_length=120),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> ActivityComparisonResponse:
    """Return date-wise, session-wise, and category-wise comparisons for Student Activity."""
    _auth, student = student_ctx
    return get_student_activity_comparison(
        db,
        student=student,
        category=category,
        subject_name=subject_name,
        date_from=date_from,
        date_to=date_to,
    )


@router.post("/me/activity/demo-seed", response_model=SimulatedGenerateResponse)
def seed_my_demo_activity(
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> SimulatedGenerateResponse:
    """Idempotently populate DEMO DATA exclusively in Student Activity & Comparison for this student."""
    _auth, student = student_ctx
    return seed_demo_activities_for_student(db, student=student)


@router.delete("/me/activity/demo-reset")
def reset_my_demo_activity(
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Reset ONLY simulated demo activity records for this student, preserving genuine records."""
    _auth, student = student_ctx
    deleted = reset_demo_activities_for_student(db, student=student)
    return {"deleted": deleted}


@router.get("/{student_id}", response_model=StudentProfileOut)
def get_student(
    student_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """Retrieve detailed student profile and historical attendance count (HOD only)."""
    return get_student_detail(db, actor_user=auth.user, student_id=student_id)


@router.patch("/{student_id}", response_model=StudentManagementActionResponse)
def edit_student(
    payload: StudentUpdateRequest,
    student_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentManagementActionResponse:
    """Edit student profile metadata (name, ID, email, batch) without altering class or attendance history."""
    return update_student_profile(
        db,
        actor_user=auth.user,
        student_id=student_id,
        payload=payload,
    )


@router.post("/{student_id}/remove-enrollment", response_model=StudentManagementActionResponse)
def remove_student_class_enrollment(
    student_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentManagementActionResponse:
    """Remove a student from their current class/section while preserving account & attendance history."""
    return remove_student_from_class(db, actor_user=auth.user, student_id=student_id)


@router.patch("/{student_id}/assignment", response_model=StudentManagementActionResponse)
def reassign_student(
    payload: StudentReassignRequest,
    student_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentManagementActionResponse:
    """Assign or transfer an existing student to another class and section (HOD only)."""
    return reassign_student_section(
        db,
        actor_user=auth.user,
        student_id=student_id,
        payload=payload,
    )


@router.patch("/{student_id}/status", response_model=StudentManagementActionResponse)
def toggle_student_status(
    payload: StudentStatusUpdateRequest,
    student_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentManagementActionResponse:
    """Activate or deactivate a student's entire account without deleting historical records (HOD only)."""
    return update_student_account_status(
        db,
        actor_user=auth.user,
        student_id=student_id,
        is_active=payload.is_active,
    )


@router.delete("/{student_id}", response_model=StudentDeleteResponse)
def delete_student_permanently(
    student_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> StudentDeleteResponse:
    """Permanently delete a student account, biometric data, and personal records (HOD only)."""
    return permanently_delete_student(db, actor_user=auth.user, student_id=student_id)
