"""Faculty listing, creation, management, and assignment endpoints (HOD only)."""

from typing import Optional

from fastapi import APIRouter, Depends, Path as ApiPath, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_hod
from app.core.database import get_db
from app.schemas.faculty import (
    EnableFacultyLoginRequest,
    EnableFacultyLoginResponse,
    FacultyAssignmentsUpdateRequest,
    FacultyCreateRequest,
    FacultyListResponse,
    FacultyStatusUpdateRequest,
    FacultyUpdateRequest,
    TeacherAssignmentInput,
    TeacherOut,
)
from app.services.faculty_service import (
    add_faculty_assignment,
    create_faculty,
    delete_faculty,
    enable_faculty_portal_login,
    get_faculty_detail,
    list_faculty,
    remove_faculty_assignment,
    update_faculty,
    update_faculty_assignments,
    update_faculty_status,
)

router = APIRouter(prefix="/faculty", tags=["Faculty"])


@router.get("", response_model=FacultyListResponse)
def get_faculty(
    search: Optional[str] = Query(default=None, max_length=120),
    department_id: Optional[int] = Query(default=None),
    class_id: Optional[int] = Query(default=None),
    section_id: Optional[int] = Query(default=None),
    include_inactive: bool = Query(default=False),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> FacultyListResponse:
    """List faculty members and their assigned classes/sections."""
    scoped_department = department_id if department_id is not None else auth.user.department_id
    return list_faculty(
        db,
        department_id=scoped_department,
        search=search,
        class_id=class_id,
        section_id=section_id,
        include_inactive=include_inactive,
    )


@router.post("", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def register_faculty(
    payload: FacultyCreateRequest,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Create a new faculty profile, teacher login account, and optional class assignments (HOD only)."""
    return create_faculty(db, actor_user=auth.user, payload=payload)


@router.get("/{teacher_id}", response_model=TeacherOut)
def get_faculty_member(
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Retrieve full details for a single faculty member (HOD only)."""
    return get_faculty_detail(db, actor_user=auth.user, teacher_id=teacher_id)


@router.patch("/{teacher_id}", response_model=TeacherOut)
def edit_faculty_member(
    payload: FacultyUpdateRequest,
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Update faculty profile metadata and synchronize linked login details (HOD only)."""
    return update_faculty(db, actor_user=auth.user, teacher_id=teacher_id, payload=payload)


@router.put("/{teacher_id}/assignments", response_model=TeacherOut)
def replace_faculty_assignments(
    payload: FacultyAssignmentsUpdateRequest,
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Assign or update subjects, classes, and sections for a faculty member (HOD only)."""
    return update_faculty_assignments(
        db,
        actor_user=auth.user,
        teacher_id=teacher_id,
        payload=payload,
    )


@router.post("/{teacher_id}/assignments", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def append_faculty_assignment(
    payload: TeacherAssignmentInput,
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Assign an additional class, section, and subject to a faculty member (HOD only)."""
    return add_faculty_assignment(
        db,
        actor_user=auth.user,
        teacher_id=teacher_id,
        item=payload,
    )


@router.delete("/{teacher_id}/assignments/{assignment_id}", response_model=TeacherOut)
def delete_single_faculty_assignment(
    teacher_id: int = ApiPath(..., gt=0),
    assignment_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Remove a single class/section assignment without deleting the faculty profile (HOD only)."""
    return remove_faculty_assignment(
        db,
        actor_user=auth.user,
        teacher_id=teacher_id,
        assignment_id=assignment_id,
    )


@router.patch("/{teacher_id}/status", response_model=TeacherOut)
def toggle_faculty_status(
    payload: FacultyStatusUpdateRequest,
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> TeacherOut:
    """Activate or deactivate a faculty profile and linked login account (HOD only)."""
    return update_faculty_status(
        db,
        actor_user=auth.user,
        teacher_id=teacher_id,
        is_active=payload.is_active,
    )


@router.delete("/{teacher_id}")
def remove_faculty_member(
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Delete an unreferenced faculty profile; rejects profiles with historical attendance records."""
    return delete_faculty(db, actor_user=auth.user, teacher_id=teacher_id)


@router.post(
    "/{teacher_id}/enable-login",
    response_model=EnableFacultyLoginResponse,
    status_code=status.HTTP_200_OK,
)
def provision_faculty_login(
    payload: EnableFacultyLoginRequest,
    teacher_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> EnableFacultyLoginResponse:
    """Enable Faculty Portal login for an existing faculty profile (HOD only)."""
    return enable_faculty_portal_login(
        db,
        actor_user=auth.user,
        teacher_id=teacher_id,
        password=payload.password,
    )
