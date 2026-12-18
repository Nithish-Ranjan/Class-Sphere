"""Faculty Portal API routes strictly protected for authenticated Teachers."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Path as ApiPath, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_teacher
from app.core.database import get_db
from app.models.faculty import TeacherProfile
from app.schemas.activity_demo import (
    ActivityComparisonResponse,
    SimulatedActivityListResponse,
    SimulatedGenerateResponse,
)
from app.schemas.class_log import (
    ClassLogListResponse,
    ClassLogNoteCreateRequest,
    ClassLogNoteOut,
    ClassLogNoteUpdateRequest,
)
from app.schemas.faculty_portal import (
    FacultyAssignmentSummaryOut,
    FacultyDashboardResponse,
    FacultyProfileOut,
    FacultyProfileUpdateRequest,
    FacultyTimetableResponse,
)
from app.services.activity_demo_service import (
    build_activity_comparison,
    clear_simulated_demo_activities,
    generate_simulated_demo_activities,
    list_simulated_activities,
)
from app.services.class_log_service import (
    create_class_log_note,
    list_class_logs,
    update_class_log_note,
)
from app.services.faculty_portal_service import (
    get_faculty_assignments_summary,
    get_faculty_dashboard,
    get_faculty_profile,
    get_faculty_timetable,
    update_faculty_profile,
)

router = APIRouter(prefix="/faculty-portal", tags=["Faculty Portal"])


@router.get("/dashboard", response_model=FacultyDashboardResponse)
def faculty_dashboard(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> FacultyDashboardResponse:
    """Return minimalistic daily overview for the signed-in faculty member."""
    _auth, teacher = teacher_ctx
    return get_faculty_dashboard(db, teacher)


@router.get("/timetable", response_model=FacultyTimetableResponse)
def faculty_timetable(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> FacultyTimetableResponse:
    """Return ONLY published timetable slots and HOD assignments belonging to this faculty member."""
    _auth, teacher = teacher_ctx
    return get_faculty_timetable(db, teacher)


@router.get("/assignments", response_model=list[FacultyAssignmentSummaryOut])
def faculty_assignments(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> list[FacultyAssignmentSummaryOut]:
    """Return HOD-configured class/section subject assignments for the signed-in faculty member."""
    _auth, teacher = teacher_ctx
    return get_faculty_assignments_summary(db, teacher)


@router.get("/demo-activity", response_model=SimulatedActivityListResponse)
def get_demo_student_activities(
    class_id: Optional[int] = Query(default=None, gt=0),
    section_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    category: Optional[str] = Query(default=None, max_length=50),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SimulatedActivityListResponse:
    """Return DEMO / SIMULATED classroom activity samples strictly for assigned classes."""
    _auth, teacher = teacher_ctx
    return list_simulated_activities(
        db,
        teacher=teacher,
        class_id=class_id,
        section_id=section_id,
        student_id=student_id,
        category=category,
        date_from=date_from,
        date_to=date_to,
    )


@router.post("/demo-activity/generate", response_model=SimulatedGenerateResponse)
def seed_demo_student_activities(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SimulatedGenerateResponse:
    """Populate simulated demonstration activity rows for this teacher's enrolled class students."""
    _auth, teacher = teacher_ctx
    return generate_simulated_demo_activities(db, teacher=teacher)


@router.delete("/demo-activity")
def delete_demo_student_activities(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Clear simulated demo records belonging to this faculty member."""
    _auth, teacher = teacher_ctx
    deleted = clear_simulated_demo_activities(db, teacher=teacher)
    return {"deleted": deleted}


@router.get("/activity-comparison", response_model=ActivityComparisonResponse)
def get_demo_activity_comparison(
    class_id: Optional[int] = Query(default=None, gt=0),
    section_id: Optional[int] = Query(default=None, gt=0),
    category: Optional[str] = Query(default=None, max_length=50),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> ActivityComparisonResponse:
    """Compare DEMO / SIMULATED classroom activity across students, classes, and sessions."""
    _auth, teacher = teacher_ctx
    return build_activity_comparison(
        db,
        teacher=teacher,
        class_id=class_id,
        section_id=section_id,
        category=category,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/class-log", response_model=ClassLogListResponse)
def get_faculty_class_log(
    class_id: Optional[int] = Query(default=None, gt=0),
    section_id: Optional[int] = Query(default=None, gt=0),
    session_status: Optional[str] = Query(default=None, max_length=30),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> ClassLogListResponse:
    """Return conducted classes, real attendance counts, scheduled timetable details, and notes."""
    _auth, teacher = teacher_ctx
    return list_class_logs(
        db,
        teacher=teacher,
        class_id=class_id,
        section_id=section_id,
        session_status=session_status,
    )


@router.post("/class-log/notes", response_model=ClassLogNoteOut, status_code=status.HTTP_201_CREATED)
def add_class_log_note(
    payload: ClassLogNoteCreateRequest,
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> ClassLogNoteOut:
    """Create a faculty note attached to an owned attendance session or assigned class."""
    auth, teacher = teacher_ctx
    return create_class_log_note(db, teacher=teacher, actor_user=auth.user, payload=payload)


@router.patch("/class-log/notes/{note_id}", response_model=ClassLogNoteOut)
def edit_class_log_note(
    payload: ClassLogNoteUpdateRequest,
    note_id: int = ApiPath(..., gt=0),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> ClassLogNoteOut:
    """Edit an existing faculty class note with updated author/timestamp auditing."""
    auth, teacher = teacher_ctx
    return update_class_log_note(
        db,
        teacher=teacher,
        actor_user=auth.user,
        note_id=note_id,
        payload=payload,
    )


@router.get("/profile", response_model=FacultyProfileOut)
def get_my_faculty_profile(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> FacultyProfileOut:
    """Return the signed-in faculty member's profile and HOD-assigned subjects/sections."""
    auth, teacher = teacher_ctx
    return get_faculty_profile(db, teacher=teacher, user=auth.user)


@router.patch("/profile", response_model=FacultyProfileOut)
def patch_my_faculty_profile(
    payload: FacultyProfileUpdateRequest,
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> FacultyProfileOut:
    """Update permitted personal profile fields (name, specialization, password) only."""
    auth, teacher = teacher_ctx
    return update_faculty_profile(db, teacher=teacher, user=auth.user, payload=payload)
