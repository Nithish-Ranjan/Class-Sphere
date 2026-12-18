"""Two-photo Attendance API routes for Faculty and Students."""

from fastapi import APIRouter, Depends, File, Path as ApiPath, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_student, require_teacher
from app.core.database import get_db
from app.models.faculty import TeacherProfile
from app.models.student import StudentProfile
from app.schemas.attendance import (
    AttendanceRecordOut,
    AttendanceSessionDetailOut,
    AttendanceSessionOut,
    ClassroomUploadResponse,
    ManualReviewRequest,
    StartAttendanceRequest,
    StudentAttendanceSessionOut,
    StudentSelfieResponse,
)
from app.services.attendance_service import (
    close_attendance_session,
    get_classroom_photo_file,
    get_faculty_session_detail,
    list_faculty_sessions,
    list_student_sessions,
    review_attendance_record,
    start_attendance_session,
    submit_student_selfie,
    upload_classroom_photo,
)

router = APIRouter(prefix="/attendance", tags=["Two-Photo Attendance"])


@router.post(
    "/sessions",
    response_model=AttendanceSessionDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def start_session(
    payload: StartAttendanceRequest,
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AttendanceSessionDetailOut:
    """Open a new attendance session linked to an assigned timetable slot or assignment."""
    auth, teacher = teacher_ctx
    return start_attendance_session(db, teacher=teacher, actor_user=auth.user, payload=payload)


@router.get("/sessions", response_model=list[AttendanceSessionOut])
def get_my_sessions(
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> list[AttendanceSessionOut]:
    """List attendance sessions owned by the signed-in faculty member."""
    _auth, teacher = teacher_ctx
    return list_faculty_sessions(db, teacher)


@router.get("/sessions/{session_id}", response_model=AttendanceSessionDetailOut)
def get_session_detail(
    session_id: int = ApiPath(..., gt=0),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AttendanceSessionDetailOut:
    """Return full roster & two-photo verification statuses for a faculty-owned session."""
    _auth, teacher = teacher_ctx
    return get_faculty_session_detail(db, teacher=teacher, session_id=session_id)


@router.post("/sessions/{session_id}/classroom-photo", response_model=ClassroomUploadResponse)
async def submit_classroom_photo(
    session_id: int = ApiPath(..., gt=0),
    file: UploadFile = File(...),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> ClassroomUploadResponse:
    """Upload a classroom photograph, detect all faces via YOLO, embed via ArcFace, and verify students."""
    auth, teacher = teacher_ctx
    return await upload_classroom_photo(
        db,
        teacher=teacher,
        actor_user=auth.user,
        session_id=session_id,
        upload_file=file,
    )


@router.get("/sessions/{session_id}/classroom-photo")
def fetch_classroom_photo(
    session_id: int = ApiPath(..., gt=0),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Serve the stored classroom photograph exclusively to the owning faculty member."""
    _auth, teacher = teacher_ctx
    photo_path, media_type = get_classroom_photo_file(db, teacher=teacher, session_id=session_id)
    return FileResponse(
        path=photo_path,
        media_type=media_type,
        headers={"Cache-Control": "no-store"},
    )


@router.post("/sessions/{session_id}/close", response_model=AttendanceSessionDetailOut)
def close_session(
    session_id: int = ApiPath(..., gt=0),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AttendanceSessionDetailOut:
    """Close attendance window and finalize Absent status for students without selfies."""
    auth, teacher = teacher_ctx
    return close_attendance_session(
        db,
        teacher=teacher,
        actor_user=auth.user,
        session_id=session_id,
    )


@router.patch("/records/{record_id}/review", response_model=AttendanceRecordOut)
def manual_review_record(
    payload: ManualReviewRequest,
    record_id: int = ApiPath(..., gt=0),
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AttendanceRecordOut:
    """Manually review and override an uncertain/exempt student attendance record with audit trail."""
    auth, teacher = teacher_ctx
    return review_attendance_record(
        db,
        teacher=teacher,
        actor_user=auth.user,
        record_id=record_id,
        payload=payload,
    )


@router.get("/student/sessions", response_model=list[StudentAttendanceSessionOut])
def student_sessions(
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> list[StudentAttendanceSessionOut]:
    """List active and recent attendance sessions for the signed-in student."""
    _auth, student = student_ctx
    return list_student_sessions(db, student)


@router.post("/sessions/{session_id}/selfie", response_model=StudentSelfieResponse)
async def upload_student_selfie(
    session_id: int = ApiPath(..., gt=0),
    file: UploadFile = File(...),
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentSelfieResponse:
    """Submit a fresh student selfie while an attendance session is open."""
    _auth, student = student_ctx
    return await submit_student_selfie(
        db,
        student=student,
        session_id=session_id,
        upload_file=file,
    )
