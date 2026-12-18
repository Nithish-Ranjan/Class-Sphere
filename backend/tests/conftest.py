"""Pytest fixtures using an isolated PostgreSQL test database."""

import os
from pathlib import Path
import shutil
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure test environment before importing app modules
TEST_DB_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/class_sphere_test"
TEST_UPLOAD_DIR = str(Path(__file__).resolve().parent / "_test_uploads")
TEST_TEMP_DIR = str(Path(__file__).resolve().parent / "_test_extraction_temp")
TEST_BIOMETRIC_DIR = str(Path(__file__).resolve().parent / "_test_biometrics")

os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["UPLOAD_DIR"] = TEST_UPLOAD_DIR
os.environ["EXTRACTION_TEMP_DIR"] = TEST_TEMP_DIR
os.environ["BIOMETRIC_STORAGE_DIR"] = TEST_BIOMETRIC_DIR
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-class-sphere-suite-123456"
os.environ.setdefault(
    "YOLO_CONFIG_DIR",
    str(Path(__file__).resolve().parents[1] / ".ultralytics"),
)

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.core.database import Base, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models.academic import (  # noqa: E402
    AcademicClass,
    AcademicYear,
    Department,
    Section,
    Semester,
)
from app.models.faculty import TeacherAssignment, TeacherProfile  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


def _ensure_test_db() -> None:
    with psycopg.connect(
        "postgresql://postgres:postgres@localhost:5432/postgres",
        autocommit=True,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                ("class_sphere_test",),
            )
            if not cur.fetchone():
                cur.execute("CREATE DATABASE class_sphere_test")


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    _ensure_test_db()
    test_engine = create_engine(TEST_DB_URL, future=True)
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    upload_path = Path(TEST_UPLOAD_DIR)
    for path in (upload_path, Path(TEST_TEMP_DIR), Path(TEST_BIOMETRIC_DIR)):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)

    yield test_engine

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    for path in (upload_path, Path(TEST_TEMP_DIR), Path(TEST_BIOMETRIC_DIR)):
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)


@pytest.fixture()
def db_session(setup_test_database):
    TestingSessionLocal = sessionmaker(
        bind=setup_test_database,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.drop_all(bind=setup_test_database)
    Base.metadata.create_all(bind=setup_test_database)

    upload_path = Path(TEST_UPLOAD_DIR)
    for path in (upload_path, Path(TEST_TEMP_DIR), Path(TEST_BIOMETRIC_DIR)):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)

    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def seeded_context(db_session):
    dept = Department(name="Computer Science & Engineering", code="CSE")
    other_dept = Department(name="Mechanical Engineering", code="ME")
    db_session.add_all([dept, other_dept])
    db_session.flush()

    hod = User(
        email="hod.test@classsphere.edu",
        full_name="Dr. Test HOD",
        password_hash=hash_password("SecurePass123!"),
        role=UserRole.HOD,
        department_id=dept.id,
        is_active=True,
    )
    teacher_user = User(
        email="teacher.test@classsphere.edu",
        full_name="Prof. Teacher Role",
        password_hash=hash_password("SecurePass123!"),
        role=UserRole.TEACHER,
        department_id=dept.id,
        is_active=True,
    )
    db_session.add_all([hod, teacher_user])

    year = AcademicYear(
        label="2026-2027",
        is_current=True,
        start_date=date(2026, 8, 1),
        end_date=date(2027, 5, 31),
    )
    db_session.add(year)
    db_session.flush()

    sem1 = Semester(academic_year_id=year.id, name="Semester 1 (Odd)", term_number=1, is_current=True)
    db_session.add(sem1)

    cls_y2 = AcademicClass(department_id=dept.id, name="B.Tech CSE - Year 2", code="CSE-Y2", year_level=2)
    cls_other = AcademicClass(department_id=other_dept.id, name="B.Tech ME - Year 2", code="ME-Y2", year_level=2)
    db_session.add_all([cls_y2, cls_other])
    db_session.flush()

    sec_a = Section(class_id=cls_y2.id, name="Section A", capacity=60)
    sec_b = Section(class_id=cls_y2.id, name="Section B", capacity=60)
    sec_empty = Section(class_id=cls_y2.id, name="Section C", capacity=45)
    db_session.add_all([sec_a, sec_b, sec_empty])
    db_session.flush()

    t1 = TeacherProfile(
        teacher_code="FAC-001",
        full_name="Prof. Alice Sharma",
        email="alice@classsphere.edu",
        department_id=dept.id,
        designation="Associate Professor",
        specialization="Algorithms",
    )
    t2 = TeacherProfile(
        teacher_code="FAC-002",
        full_name="Dr. Bob Nair",
        email="bob@classsphere.edu",
        department_id=dept.id,
        designation="Assistant Professor",
        specialization="Databases",
    )
    t3 = TeacherProfile(
        teacher_code="FAC-003",
        full_name="Prof. Carol Iyer",
        email="carol@classsphere.edu",
        department_id=dept.id,
        designation="Professor",
        specialization="Networks",
    )
    db_session.add_all([t1, t2, t3])
    db_session.flush()

    # Assign t1 (two subjects -> must deduplicate!) and t2 to Section A; t3 only to Section B
    db_session.add_all(
        [
            TeacherAssignment(
                teacher_id=t1.id,
                academic_year_id=year.id,
                semester_id=sem1.id,
                class_id=cls_y2.id,
                section_id=sec_a.id,
                subject_name="Algorithms",
                subject_code="CS201",
            ),
            TeacherAssignment(
                teacher_id=t1.id,
                academic_year_id=year.id,
                semester_id=sem1.id,
                class_id=cls_y2.id,
                section_id=sec_a.id,
                subject_name="Algorithms Lab",
                subject_code="CS201L",
            ),
            TeacherAssignment(
                teacher_id=t2.id,
                academic_year_id=year.id,
                semester_id=sem1.id,
                class_id=cls_y2.id,
                section_id=sec_a.id,
                subject_name="DBMS",
                subject_code="CS203",
            ),
            TeacherAssignment(
                teacher_id=t3.id,
                academic_year_id=year.id,
                semester_id=sem1.id,
                class_id=cls_y2.id,
                section_id=sec_b.id,
                subject_name="Computer Networks",
                subject_code="CS205",
            ),
        ]
    )
    db_session.commit()

    return {
        "dept": dept,
        "other_dept": other_dept,
        "hod": hod,
        "teacher_user": teacher_user,
        "year": year,
        "sem1": sem1,
        "cls_y2": cls_y2,
        "sec_a": sec_a,
        "sec_b": sec_b,
        "sec_empty": sec_empty,
    }


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
