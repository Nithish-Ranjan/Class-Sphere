"""Academic structure schemas."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class SemesterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    academic_year_id: int
    name: str
    term_number: int
    is_current: bool


class AcademicYearOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    is_current: bool
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    semesters: List[SemesterOut] = []


class SectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    name: str
    capacity: int


class AcademicClassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_id: int
    name: str
    code: str
    year_level: int
    department_name: Optional[str] = None
    sections: List[SectionOut] = []


class AcademicStructureResponse(BaseModel):
    """Aggregated academic structure used across HOD selectors and pages."""

    departments: List[DepartmentOut]
    academic_years: List[AcademicYearOut]
    semesters: List[SemesterOut]
    classes: List[AcademicClassOut]
    sections: List[SectionOut]
