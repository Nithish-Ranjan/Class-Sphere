"""Academic structure endpoints for departments, years, semesters, classes, and sections."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_hod
from app.core.database import get_db
from app.schemas.academic import AcademicStructureResponse
from app.services.academic_service import get_academic_structure

router = APIRouter(prefix="/academic", tags=["Academic Structure"])


@router.get("/structure", response_model=AcademicStructureResponse)
def academic_structure(
    department_id: Optional[int] = Query(default=None),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> AcademicStructureResponse:
    """Return academic years, semesters, departments, classes, and sections."""
    scoped_department = department_id if department_id is not None else auth.user.department_id
    return get_academic_structure(db, department_id=scoped_department)
