"""Idempotent database migration script to normalize Class (1-8) and Section (A, B, C) structure
and ensure the existing 5B CSE timetable is assigned to Academic Year 2026-2027, Class 5, Section B.

Preserves all existing students, faculty, assignments, timetable entries, attendance sessions & records.
"""

from sqlalchemy import select, text

from app.core.database import SessionLocal
from app.models.academic import AcademicClass, AcademicYear, Department, Section
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.timetable import Timetable


def run_normalization() -> None:
    db = SessionLocal()
    try:
        # 1. Academic Year: ensure 2026-2027 is current, preserving 2025-2026 as historical
        years = list(db.execute(select(AcademicYear)).scalars().all())
        current_year = next((y for y in years if y.label in ("2026-2027", "2026–2027")), None)
        if current_year is None:
            raise RuntimeError("Expected AcademicYear '2026-2027' to exist in database.")
        for y in years:
            y.is_current = y.id == current_year.id

        # 2. Identify CSE department and the live 5B class (id=2 if present, else code '5' or '5B-CSE')
        dept = db.execute(select(Department).where(Department.code == "CSE")).scalar_one_or_none()
        if dept is None:
            dept = db.execute(select(Department).order_by(Department.id.asc())).scalars().first()
        if dept is None:
            raise RuntimeError("No department found in database.")

        live_class_5 = db.execute(
            select(AcademicClass).where(
                AcademicClass.department_id == dept.id,
                AcademicClass.code.in_(["5B-CSE", "5"]),
            )
        ).scalars().first()
        if live_class_5 is None:
            raise RuntimeError("Could not find existing 5B-CSE or Class 5 record to preserve.")

        # Temporarily ensure no code collision before renaming to '5'
        if live_class_5.code != "5":
            existing_code_5 = db.execute(
                select(AcademicClass).where(
                    AcademicClass.department_id == dept.id,
                    AcademicClass.code == "5",
                    AcademicClass.id != live_class_5.id,
                )
            ).scalar_one_or_none()
            if existing_code_5 is not None:
                raise RuntimeError("Unexpected conflicting class with code '5'.")

        live_class_5.name = "5"
        live_class_5.code = "5"
        live_class_5.year_level = 5
        db.flush()

        # Normalize sections of Class 5 -> A, B, C while preserving existing IDs
        sec_map_5: dict[str, Section] = {}
        for sec in list(db.execute(select(Section).where(Section.class_id == live_class_5.id)).scalars().all()):
            cleaned = sec.name.strip()
            if cleaned.lower().startswith("section "):
                cleaned = cleaned[8:].strip()
            if cleaned.upper().startswith("A"):
                target_letter = "A"
            elif cleaned.upper().startswith("B"):
                target_letter = "B"
            elif cleaned.upper().startswith("C"):
                target_letter = "C"
            else:
                target_letter = cleaned.upper()[:1]
            sec.name = target_letter
            sec_map_5[target_letter] = sec
        db.flush()

        for letter in ("A", "B", "C"):
            if letter not in sec_map_5:
                new_sec = Section(class_id=live_class_5.id, name=letter, capacity=60)
                db.add(new_sec)
                db.flush()
                sec_map_5[letter] = new_sec

        # 3. Repoint any historical rows referencing legacy combined classes (e.g. 5A-CSE, 5C-CSE)
        legacy_classes = list(
            db.execute(
                select(AcademicClass).where(
                    AcademicClass.department_id == dept.id,
                    AcademicClass.code.in_(["5A-CSE", "5C-CSE"]),
                )
            ).scalars().all()
        )
        for lc in legacy_classes:
            lc_sections = list(db.execute(select(Section).where(Section.class_id == lc.id)).scalars().all())
            for lsec in lc_sections:
                target_letter = "A" if "A" in lsec.name.upper() else ("C" if "C" in lsec.name.upper() else "B")
                if "5A" in lc.code.upper() and lsec.name.upper() in ("A", "SECTION A"):
                    target_letter = "A"
                elif "5C" in lc.code.upper():
                    target_letter = "C"
                dest_sec = sec_map_5[target_letter]

                # Repoint safe tables (archived timetables, extraction jobs, students, assignments, etc.)
                for table in (
                    "timetables",
                    "extraction_jobs",
                    "student_profiles",
                    "teacher_assignments",
                    "attendance_sessions",
                    "attendance_records",
                    "simulated_student_activities",
                    "class_log_notes",
                    "sos_incidents",
                ):
                    db.execute(
                        text(
                            f"UPDATE {table} SET class_id = :new_cls, section_id = :new_sec "
                            f"WHERE class_id = :old_cls AND section_id = :old_sec"
                        ),
                        {
                            "new_cls": live_class_5.id,
                            "new_sec": dest_sec.id,
                            "old_cls": lc.id,
                            "old_sec": lsec.id,
                        },
                    )
            db.flush()
            db.delete(lc)
        db.flush()

        # 4. Ensure numeric classes 1..8 exist for the department, each with sections A, B, C
        for num in range(1, 9):
            code = str(num)
            cls_obj = db.execute(
                select(AcademicClass).where(
                    AcademicClass.department_id == dept.id,
                    AcademicClass.code == code,
                )
            ).scalar_one_or_none()
            if cls_obj is None:
                cls_obj = AcademicClass(
                    department_id=dept.id,
                    name=code,
                    code=code,
                    year_level=num,
                )
                db.add(cls_obj)
                db.flush()
            existing_letters = {
                s.name.upper(): s
                for s in db.execute(select(Section).where(Section.class_id == cls_obj.id)).scalars().all()
            }
            for letter in ("A", "B", "C"):
                if letter not in existing_letters:
                    db.add(Section(class_id=cls_obj.id, name=letter, capacity=60))

        db.flush()

        # 5. Confirm existing published timetable is assigned to AY 2026-2027, Class 5, Section B
        pub_tt = db.execute(
            select(Timetable).where(Timetable.status == "published").order_by(Timetable.id.desc())
        ).scalars().first()
        if pub_tt is not None:
            pub_tt.academic_year_id = current_year.id
            pub_tt.class_id = live_class_5.id
            pub_tt.section_id = sec_map_5["B"].id

        # 6. Backfill classroom_unidentified_faces on existing processed attendance sessions
        sessions = list(
            db.execute(
                select(AttendanceSession).where(AttendanceSession.classroom_photo_uploaded_at.is_not(None))
            ).scalars().all()
        )
        for sess in sessions:
            raw_faces = sess.classroom_face_embeddings or []
            matched_indices = set(
                db.execute(
                    select(AttendanceRecord.classroom_face_index).where(
                        AttendanceRecord.session_id == sess.id,
                        AttendanceRecord.classroom_face_index.is_not(None),
                        AttendanceRecord.final_status.in_(["present", "not_sure"]),
                    )
                ).scalars().all()
            )
            unid_count = sum(
                1
                for item in raw_faces
                if isinstance(item, dict)
                and int(item.get("face_index", -1)) not in matched_indices
            )
            sess.classroom_unidentified_faces = unid_count

        db.commit()
        print("Normalization complete:")
        print("  Current AY:", current_year.label, f"(id={current_year.id})")
        all_cls = db.execute(
            select(AcademicClass).where(AcademicClass.department_id == dept.id).order_by(AcademicClass.year_level.asc())
        ).scalars().all()
        for c in all_cls:
            secs = [s.name for s in sorted(c.sections, key=lambda x: x.name)]
            print(f"  Class {c.code} (id={c.id}, name={c.name}): sections={secs}")
        if pub_tt:
            print(
                f"  Published timetable id={pub_tt.id}: year_id={pub_tt.academic_year_id}, "
                f"class_id={pub_tt.class_id}, section_id={pub_tt.section_id}"
            )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_normalization()
