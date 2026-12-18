"""Academic structure retrieval and validation service."""

from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicClass, AcademicYear, Department, Section, Semester
from app.schemas.academic import (
    AcademicClassOut,
    AcademicStructureResponse,
    AcademicYearOut,
    DepartmentOut,
    SectionOut,
    SemesterOut,
)


def get_academic_structure(db: Session, department_id: Optional[int] = None) -> AcademicStructureResponse:
    """Fetch departments, academic years, semesters, classes, and sections from PostgreSQL."""
    dept_stmt = select(Department).order_by(Department.name.asc())
    if department_id is not None:
        dept_stmt = dept_stmt.where(Department.id == department_id)
    departments = list(db.execute(dept_stmt).scalars().all())

    years = list(
        db.execute(
            select(AcademicYear)
            .options(joinedload(AcademicYear.semesters))
            .order_by(AcademicYear.is_current.desc(), AcademicYear.label.desc())
        )
        .unique()
        .scalars()
        .all()
    )

    semesters = list(
        db.execute(select(Semester).order_by(Semester.academic_year_id.desc(), Semester.term_number.asc()))
        .scalars()
        .all()
    )

    class_stmt = (
        select(AcademicClass)
        .options(joinedload(AcademicClass.sections), joinedload(AcademicClass.department))
        .order_by(AcademicClass.year_level.asc(), AcademicClass.name.asc())
    )
    if department_id is not None:
        class_stmt = class_stmt.where(AcademicClass.department_id == department_id)
    classes = list(db.execute(class_stmt).unique().scalars().all())

    section_stmt = select(Section).order_by(Section.class_id.asc(), Section.name.asc())
    if department_id is not None:
        section_stmt = section_stmt.join(AcademicClass).where(AcademicClass.department_id == department_id)
    sections = list(db.execute(section_stmt).scalars().all())

    return AcademicStructureResponse(
        departments=[DepartmentOut.model_validate(d) for d in departments],
        academic_years=[
            AcademicYearOut(
                id=y.id,
                label=y.label,
                is_current=y.is_current,
                start_date=y.start_date,
                end_date=y.end_date,
                semesters=sorted(
                    [SemesterOut.model_validate(s) for s in y.semesters],
                    key=lambda item: item.term_number,
                ),
            )
            for y in years
        ],
        semesters=[SemesterOut.model_validate(s) for s in semesters],
        classes=[
            AcademicClassOut(
                id=c.id,
                department_id=c.department_id,
                name=c.name,
                code=c.code,
                year_level=c.year_level,
                department_name=c.department.name if c.department else None,
                sections=sorted(
                    [SectionOut.model_validate(sec) for sec in c.sections],
                    key=lambda item: item.name,
                ),
            )
            for c in classes
        ],
        sections=[SectionOut.model_validate(sec) for sec in sections],
    )


def validate_academic_scope(
    db: Session,
    *,
    academic_year_id: int,
    semester_id: int,
    department_id: int,
    class_id: int,
    section_id: int,
) -> tuple[AcademicYear, Semester, Department, AcademicClass, Section]:
    """Validate existence and hierarchical relationships of academic selections."""
    academic_year = db.get(AcademicYear, academic_year_id)
    if not academic_year:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected academic year was not found.",
        )

    semester = db.get(Semester, semester_id)
    if not semester or semester.academic_year_id != academic_year.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected semester does not belong to the chosen academic year.",
        )

    department = db.get(Department, department_id)
    if not department:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected department was not found.",
        )

    academic_class = db.get(AcademicClass, class_id)
    if not academic_class or academic_class.department_id != department.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected class does not belong to the chosen department.",
        )

    section = db.get(Section, section_id)
    if not section or section.class_id != academic_class.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected section does not belong to the chosen class.",
        )

    return academic_year, semester, department, academic_class, section
