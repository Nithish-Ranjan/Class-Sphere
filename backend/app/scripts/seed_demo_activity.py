"""Idempotent demo-only seeder for Student Activity and Activity Comparison.

Strictly populates ONLY `simulated_student_activities` (`is_simulated=True`) using existing
student profiles, classes, and faculty records. Never creates demo accounts or modifies
attendance, timetables, faculty, or HOD records.
"""

import argparse

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.student import StudentProfile
from app.services.student_portal_service import (
    reset_demo_activities_for_student,
    seed_demo_activities_for_student,
)


def seed_all_existing_students(*, reset_first: bool = False) -> tuple[int, int]:
    total_created = 0
    total_deleted = 0
    with SessionLocal() as db:
        students = list(
            db.execute(select(StudentProfile).where(StudentProfile.is_active.is_(True)))
            .scalars()
            .all()
        )
        for stu in students:
            if reset_first:
                total_deleted += reset_demo_activities_for_student(db, student=stu)
            res = seed_demo_activities_for_student(db, student=stu)
            total_created += res.created_count
    return total_created, total_deleted


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Idempotently seed or reset DEMO DATA strictly for Student Activity & Comparison."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset existing simulated demo rows before re-seeding (preserves genuine rows).",
    )
    args = parser.parse_args()
    created, deleted = seed_all_existing_students(reset_first=args.reset)
    print(f"Demo activity seed complete: created={created}, reset_deleted={deleted}.")
