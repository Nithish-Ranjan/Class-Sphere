"""Idempotent seed script for academic structure, faculty profiles, and assignments."""

from datetime import date

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.academic import AcademicClass, AcademicYear, Department, Section, Semester
from app.models.faculty import TeacherAssignment, TeacherProfile


def _get_or_create_department(db, name: str, code: str) -> Department:
    dept = db.execute(select(Department).where(Department.code == code)).scalar_one_or_none()
    if not dept:
        dept = Department(name=name, code=code)
        db.add(dept)
        db.flush()
    return dept


def _get_or_create_year(db, label: str, is_current: bool, start_date: date, end_date: date) -> AcademicYear:
    year = db.execute(select(AcademicYear).where(AcademicYear.label == label)).scalar_one_or_none()
    if not year:
        year = AcademicYear(
            label=label,
            is_current=is_current,
            start_date=start_date,
            end_date=end_date,
        )
        db.add(year)
        db.flush()
    return year


def _get_or_create_semester(db, academic_year_id: int, name: str, term_number: int, is_current: bool) -> Semester:
    sem = db.execute(
        select(Semester).where(
            Semester.academic_year_id == academic_year_id,
            Semester.name == name,
        )
    ).scalar_one_or_none()
    if not sem:
        sem = Semester(
            academic_year_id=academic_year_id,
            name=name,
            term_number=term_number,
            is_current=is_current,
        )
        db.add(sem)
        db.flush()
    return sem


def _get_or_create_class(db, department_id: int, name: str, code: str, year_level: int) -> AcademicClass:
    cls = db.execute(
        select(AcademicClass).where(
            AcademicClass.department_id == department_id,
            AcademicClass.code == code,
        )
    ).scalar_one_or_none()
    if not cls:
        cls = AcademicClass(
            department_id=department_id,
            name=name,
            code=code,
            year_level=year_level,
        )
        db.add(cls)
        db.flush()
    return cls


def _get_or_create_section(db, class_id: int, name: str, capacity: int) -> Section:
    sec = db.execute(
        select(Section).where(Section.class_id == class_id, Section.name == name)
    ).scalar_one_or_none()
    if not sec:
        sec = Section(class_id=class_id, name=name, capacity=capacity)
        db.add(sec)
        db.flush()
    return sec


def _get_or_create_teacher(
    db,
    *,
    teacher_code: str,
    full_name: str,
    email: str,
    department_id: int,
    designation: str,
    specialization: str,
) -> TeacherProfile:
    teacher = db.execute(
        select(TeacherProfile).where(TeacherProfile.teacher_code == teacher_code)
    ).scalar_one_or_none()
    if not teacher:
        teacher = TeacherProfile(
            teacher_code=teacher_code,
            full_name=full_name,
            email=email,
            department_id=department_id,
            designation=designation,
            specialization=specialization,
            is_active=True,
        )
        db.add(teacher)
        db.flush()
    return teacher


def _get_or_create_assignment(
    db,
    *,
    teacher_id: int,
    academic_year_id: int,
    semester_id: int,
    class_id: int,
    section_id: int,
    subject_name: str,
    subject_code: str,
) -> None:
    existing = db.execute(
        select(TeacherAssignment).where(
            TeacherAssignment.teacher_id == teacher_id,
            TeacherAssignment.academic_year_id == academic_year_id,
            TeacherAssignment.semester_id == semester_id,
            TeacherAssignment.class_id == class_id,
            TeacherAssignment.section_id == section_id,
            TeacherAssignment.subject_name == subject_name,
        )
    ).scalar_one_or_none()
    if not existing:
        db.add(
            TeacherAssignment(
                teacher_id=teacher_id,
                academic_year_id=academic_year_id,
                semester_id=semester_id,
                class_id=class_id,
                section_id=section_id,
                subject_name=subject_name,
                subject_code=subject_code,
            )
        )


def seed_all() -> None:
    with SessionLocal() as db:
        cse = _get_or_create_department(db, "Computer Science & Engineering", "CSE")
        _get_or_create_department(db, "Electronics & Communication Engineering", "ECE")

        yr_current = _get_or_create_year(db, "2026-2027", True, date(2026, 8, 1), date(2027, 5, 31))
        yr_prev = _get_or_create_year(db, "2025-2026", False, date(2025, 8, 1), date(2026, 5, 31))

        sem_odd = _get_or_create_semester(db, yr_current.id, "Semester 1 (Odd)", 1, True)
        sem_even = _get_or_create_semester(db, yr_current.id, "Semester 2 (Even)", 2, False)
        _get_or_create_semester(db, yr_prev.id, "Semester 1 (Odd)", 1, False)

        cls_5a = _get_or_create_class(db, cse.id, "5A CSE", "5A-CSE", 3)
        cls_5b = _get_or_create_class(db, cse.id, "5B CSE", "5B-CSE", 3)
        cls_5c = _get_or_create_class(db, cse.id, "5C CSE", "5C-CSE", 3)

        _get_or_create_section(db, cls_5a.id, "Section A", 64)
        _get_or_create_section(db, cls_5a.id, "Section B", 62)
        _get_or_create_section(db, cls_5b.id, "Section A", 60)
        sec_5b = _get_or_create_section(db, cls_5b.id, "Section B", 69)
        _get_or_create_section(db, cls_5c.id, "Section A", 58)
        _get_or_create_section(db, cls_5c.id, "Section B", 58)

        # Real 5B CSE Faculty Profiles (V SEM B Section timetable source of truth)
        f1 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-101",
            full_name="Dr. R N Kulkarni",
            email="rn.kulkarni@classsphere.edu",
            department_id=cse.id,
            designation="Professor & HOD",
            specialization="Software Engineering & Project Management (22CS51)",
        )
        f2 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-102",
            full_name="Dr. Muhibur Rahaman",
            email="muhibur.rahaman@classsphere.edu",
            department_id=cse.id,
            designation="Professor",
            specialization="Computer Networks (22CS52)",
        )
        f3 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-103",
            full_name="Dr. Paniram Prasad",
            email="paniram.prasad@classsphere.edu",
            department_id=cse.id,
            designation="Professor",
            specialization="Artificial Intelligence (22CS53)",
        )
        f4 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-104",
            full_name="Ms. Manjula K",
            email="manjula.k@classsphere.edu",
            department_id=cse.id,
            designation="Assistant Professor",
            specialization="AI Lab (22CSL54)",
        )
        f5 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-105",
            full_name="Mr. Sreenivasa M",
            email="sreenivasa.m@classsphere.edu",
            department_id=cse.id,
            designation="Assistant Professor",
            specialization="AI Lab (22CSL54)",
        )
        f6 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-106",
            full_name="Dr. C K Srinivas",
            email="ck.srinivas@classsphere.edu",
            department_id=cse.id,
            designation="Professor",
            specialization="NoSQL (22CS553)",
        )
        f7 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-107",
            full_name="Mrs. Steffi Nivedita",
            email="steffi.nivedita@classsphere.edu",
            department_id=cse.id,
            designation="Assistant Professor",
            specialization="Mini Project (22CSMP56)",
        )
        f8 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-108",
            full_name="Mrs. Brunda Reddy",
            email="brunda.reddy@classsphere.edu",
            department_id=cse.id,
            designation="Assistant Professor",
            specialization="Environmental Studies (22ES58)",
        )
        f9 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-109",
            full_name="Dr. Sudhakar A",
            email="sudhakar.a@classsphere.edu",
            department_id=cse.id,
            designation="Associate Professor",
            specialization="Computer Networks Lab (22CSLXX)",
        )
        f10 = _get_or_create_teacher(
            db,
            teacher_code="FAC-CSE-110",
            full_name="Ms. Divyanjali",
            email="divyanjali@classsphere.edu",
            department_id=cse.id,
            designation="Assistant Professor",
            specialization="Computer Networks Lab (22CSLXX)",
        )

        for teacher, subj_name, subj_code in [
            (f1, "SEPM", "22CS51"),
            (f2, "CN", "22CS52"),
            (f3, "AI", "22CS53"),
            (f4, "AI Lab", "22CSL54"),
            (f5, "AI Lab", "22CSL54"),
            (f6, "NoSQL", "22CS553"),
            (f7, "Mini Project", "22CSMP56"),
            (f8, "ENV", "22ES58"),
            (f9, "Computer Networks Lab", "22CSLXX"),
            (f10, "Computer Networks Lab", "22CSLXX"),
        ]:
            _get_or_create_assignment(
                db,
                teacher_id=teacher.id,
                academic_year_id=yr_current.id,
                semester_id=sem_odd.id,
                class_id=cls_5b.id,
                section_id=sec_5b.id,
                subject_name=subj_name,
                subject_code=subj_code,
            )

        db.commit()
        print("Academic structure and faculty records seeded successfully.")


if __name__ == "__main__":
    seed_all()
