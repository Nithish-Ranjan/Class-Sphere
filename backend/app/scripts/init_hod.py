"""Secure CLI utility to initialize the first HOD account in PostgreSQL."""

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.academic import Department
from app.models.user import User, UserRole
from app.services.activity_service import record_activity


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize an HOD account for Class Sphere securely."
    )
    parser.add_argument("--email", help="HOD email address (or set HOD_EMAIL env var)")
    parser.add_argument("--name", help="HOD full name (or set HOD_NAME env var)")
    parser.add_argument(
        "--password",
        help="HOD password (prefer interactive prompt or HOD_PASSWORD env var)",
    )
    parser.add_argument(
        "--department-code",
        default=os.getenv("HOD_DEPARTMENT_CODE", "CSE"),
        help="Department code to assign the HOD to (default: CSE)",
    )
    parser.add_argument(
        "--department-name",
        default=os.getenv("HOD_DEPARTMENT_NAME", "Computer Science & Engineering"),
        help="Department name used if creating the department",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    email = (args.email or os.getenv("HOD_EMAIL") or "").strip().lower()
    if not email:
        email = input("HOD Email: ").strip().lower()
    if "@" not in email:
        print("Error: Please provide a valid email address.", file=sys.stderr)
        return 1

    full_name = (args.name or os.getenv("HOD_NAME") or "").strip()
    if not full_name:
        full_name = input("HOD Full Name: ").strip()
    if len(full_name) < 2:
        print("Error: Full name must be at least 2 characters.", file=sys.stderr)
        return 1

    password = args.password or os.getenv("HOD_PASSWORD") or ""
    if not password:
        password = getpass.getpass("HOD Password (min 8 chars): ")
        confirm = getpass.getpass("Confirm Password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.", file=sys.stderr)
        return 1

    dept_code = args.department_code.strip().upper()
    dept_name = args.department_name.strip()

    with SessionLocal() as db:
        existing_user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing_user:
            print(f"Account already exists for {email} (role={existing_user.role.value}).")
            return 0

        department = db.execute(select(Department).where(Department.code == dept_code)).scalar_one_or_none()
        if not department:
            department = Department(name=dept_name, code=dept_code)
            db.add(department)
            db.flush()
            print(f"Created department: {department.name} ({department.code})")

        hod_user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=UserRole.HOD,
            department_id=department.id,
            is_active=True,
        )
        db.add(hod_user)
        db.flush()

        record_activity(
            db,
            actor_id=hod_user.id,
            action="hod_initialized",
            entity_type="user",
            entity_id=hod_user.id,
            summary=f"Initialized HOD account for {hod_user.full_name} ({department.code}).",
        )
        db.commit()
        print(f"Successfully initialized HOD account: {hod_user.email} -> {department.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
