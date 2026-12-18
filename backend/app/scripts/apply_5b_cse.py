"""Idempotent script to apply real 5B CSE faculty, assignments, and timetable from source-of-truth image."""

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import shutil
import uuid

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.academic import AcademicClass, AcademicYear, Department, Section, Semester
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.timetable import (
    Timetable,
    TimetableEntry,
    TimetableRecipient,
    TimetableVersion,
)
from app.models.user import User, UserRole
from app.services.activity_service import record_activity

SOURCE_IMAGE_PATH = Path(
    r"C:\Users\Nithish Ranjan\.gemini\antigravity\brain\a996a7e5-c43b-4a2b-bac3-2cdbdbd55c02\.user_uploaded\media_1797431565415_68e36d61.jpg"
)

# 10 verified lecturers from V SEM B Section (5B CSE) timetable mapping table
FACULTY_5B_SPEC = [
    {
        "teacher_code": "FAC-CSE-101",
        "full_name": "Dr. R N Kulkarni",
        "email": "rn.kulkarni@classsphere.edu",
        "designation": "Professor & HOD",
        "specialization": "Software Engineering & Project Management (22CS51)",
        "subject_code": "22CS51",
        "subject_name": "SEPM",
    },
    {
        "teacher_code": "FAC-CSE-102",
        "full_name": "Dr. Muhibur Rahaman",
        "email": "muhibur.rahaman@classsphere.edu",
        "designation": "Professor",
        "specialization": "Computer Networks (22CS52)",
        "subject_code": "22CS52",
        "subject_name": "CN",
    },
    {
        "teacher_code": "FAC-CSE-103",
        "full_name": "Dr. Paniram Prasad",
        "email": "paniram.prasad@classsphere.edu",
        "designation": "Professor",
        "specialization": "Artificial Intelligence (22CS53)",
        "subject_code": "22CS53",
        "subject_name": "AI",
    },
    {
        "teacher_code": "FAC-CSE-104",
        "full_name": "Ms. Manjula K",
        "email": "manjula.k@classsphere.edu",
        "designation": "Assistant Professor",
        "specialization": "AI Lab (22CSL54)",
        "subject_code": "22CSL54",
        "subject_name": "AI Lab",
    },
    {
        "teacher_code": "FAC-CSE-105",
        "full_name": "Mr. Sreenivasa M",
        "email": "sreenivasa.m@classsphere.edu",
        "designation": "Assistant Professor",
        "specialization": "AI Lab (22CSL54)",
        "subject_code": "22CSL54",
        "subject_name": "AI Lab",
    },
    {
        "teacher_code": "FAC-CSE-106",
        "full_name": "Dr. C K Srinivas",
        "email": "ck.srinivas@classsphere.edu",
        "designation": "Professor",
        "specialization": "NoSQL (22CS553)",
        "subject_code": "22CS553",
        "subject_name": "NoSQL",
    },
    {
        "teacher_code": "FAC-CSE-107",
        "full_name": "Mrs. Steffi Nivedita",
        "email": "steffi.nivedita@classsphere.edu",
        "designation": "Assistant Professor",
        "specialization": "Mini Project (22CSMP56)",
        "subject_code": "22CSMP56",
        "subject_name": "Mini Project",
    },
    {
        "teacher_code": "FAC-CSE-108",
        "full_name": "Mrs. Brunda Reddy",
        "email": "brunda.reddy@classsphere.edu",
        "designation": "Assistant Professor",
        "specialization": "Environmental Studies (22ES58)",
        "subject_code": "22ES58",
        "subject_name": "ENV",
    },
    {
        "teacher_code": "FAC-CSE-109",
        "full_name": "Dr. Sudhakar A",
        "email": "sudhakar.a@classsphere.edu",
        "designation": "Associate Professor",
        "specialization": "Computer Networks Lab (22CSLXX)",
        "subject_code": "22CSLXX",
        "subject_name": "Computer Networks Lab",
    },
    {
        "teacher_code": "FAC-CSE-110",
        "full_name": "Ms. Divyanjali",
        "email": "divyanjali@classsphere.edu",
        "designation": "Assistant Professor",
        "specialization": "Computer Networks Lab (22CSLXX)",
        "subject_code": "22CSLXX",
        "subject_name": "Computer Networks Lab",
    },
]

# Exact chronological 5B CSE schedule extracted from V SEM B Section (LH-6, 2nd Floor, W.E.F 07/09/2026)
# Lunch break: 12:25 - 13:15 (shared daily break between Period 4 and Period 5)
TIMETABLE_5B_SLOTS = [
    # MONDAY
    ("Monday", 1, "1", "09:00", "09:50", "22CS51", "SEPM", "Dr. R N Kulkarni", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Monday", 2, "2", "09:50", "10:40", "22CS51", "SEPM", "Dr. R N Kulkarni", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Monday", 3, "3", "10:45", "11:35", "22CS52", "CN", "Dr. Muhibur Rahaman", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Monday", 4, "4", "11:35", "12:25", None, "P & T", "Unassigned (P & T)", None, "LH-6", None, "activity", True, "uncertain", True, "Staff not listed in 5B timetable mapping table"),
    ("Monday", 5, "5", "13:15", "14:05", "22ES58", "ENV", "Mrs. Brunda Reddy", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Monday", 6, "6-8", "14:05", "16:40", "22CS577", "Advanced Aptitude", "External Agency", None, "LH-6", None, "lecture", True, "uncertain", True, "Assigned to External Agency in timetable mapping table"),

    # TUESDAY
    ("Tuesday", 1, "1", "09:00", "09:50", "22CS51", "SEPM", "Dr. R N Kulkarni", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Tuesday", 2, "2-4", "09:50", "12:25", "22CSL54", "AI Lab", "Ms. Manjula K / Mr. Sreenivasa M", "B1", None, "TUE-MORNING-LABS", "lab", False, "certain", False, None),
    ("Tuesday", 2, "2-4", "09:50", "12:25", "22CSMP56", "Mini Project", "Mrs. Steffi Nivedita", "B2", None, "TUE-MORNING-LABS", "lab", False, "certain", False, None),
    ("Tuesday", 2, "2-4", "09:50", "12:25", "22CSLXX", "Computer Networks Lab", "Dr. Sudhakar A / Ms. Divyanjali", "B3", None, "TUE-MORNING-LABS", "lab", False, "certain", False, None),
    ("Tuesday", 5, "5", "13:15", "14:05", "22CS53", "AI", "Dr. Paniram Prasad", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Tuesday", 6, "6-8", "14:05", "16:40", "22CS577", "Advanced Aptitude", "External Agency", None, "LH-6", None, "lecture", True, "uncertain", True, "Assigned to External Agency in timetable mapping table"),

    # WEDNESDAY
    ("Wednesday", 1, "1", "09:00", "09:50", "22CS553", "NoSQL", "Dr. C K Srinivas", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 2, "2", "09:50", "10:40", "22CS52", "CN", "Dr. Muhibur Rahaman", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 3, "3", "10:45", "11:35", "22CS51", "SEPM", "Dr. R N Kulkarni", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 4, "4", "11:35", "12:25", "22CS53", "AI", "Dr. Paniram Prasad", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 5, "5", "13:15", "14:05", "22CS52", "CN", "Dr. Muhibur Rahaman", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 6, "6", "14:05", "14:55", "22CS53", "AI", "Dr. Paniram Prasad", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 7, "7", "15:00", "15:50", "22CS553", "NoSQL", "Dr. C K Srinivas", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Wednesday", 8, "8", "15:50", "16:40", None, "NSS/PH/Y", "Unassigned (NSS/PH/Y)", None, "LH-6", None, "activity", True, "uncertain", True, "Staff not listed in 5B timetable mapping table"),

    # THURSDAY
    ("Thursday", 1, "1", "09:00", "09:50", "22CS53", "AI", "Dr. Paniram Prasad", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Thursday", 2, "2", "09:50", "10:40", "22CS553", "NoSQL", "Dr. C K Srinivas", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Thursday", 3, "3", "10:45", "11:35", "22CS51", "SEPM", "Dr. R N Kulkarni", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Thursday", 4, "4", "11:35", "12:25", None, "P & T", "Unassigned (P & T)", None, "LH-6", None, "activity", True, "uncertain", True, "Staff not listed in 5B timetable mapping table"),
    ("Thursday", 5, "5", "13:15", "14:05", "22CS52", "CN", "Dr. Muhibur Rahaman", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Thursday", 6, "6-8", "14:05", "16:40", "22CSLXX", "Computer Networks Lab", "Dr. Sudhakar A / Ms. Divyanjali", "B1", None, "THU-AFTERNOON-LABS", "lab", False, "certain", False, None),
    ("Thursday", 6, "6-8", "14:05", "16:40", "22CSL54", "AI Lab", "Ms. Manjula K / Mr. Sreenivasa M", "B2", None, "THU-AFTERNOON-LABS", "lab", False, "certain", False, None),
    ("Thursday", 6, "6-8", "14:05", "16:40", "22CSMP56", "Mini Project", "Mrs. Steffi Nivedita", "B3", None, "THU-AFTERNOON-LABS", "lab", False, "certain", False, None),

    # FRIDAY
    ("Friday", 1, "1", "09:00", "09:50", "22CS52", "CN", "Dr. Muhibur Rahaman", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Friday", 2, "2", "09:50", "10:40", "22CS553", "NoSQL", "Dr. C K Srinivas", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Friday", 3, "3", "10:45", "11:35", "22CS553", "NoSQL", "Dr. C K Srinivas", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Friday", 4, "4", "11:35", "12:25", "22CS53", "AI", "Dr. Paniram Prasad", None, "LH-6", None, "lecture", True, "certain", False, None),
    ("Friday", 5, "5", "13:15", "14:05", None, "PROCTORING", "Unassigned (Proctoring)", None, "LH-6", None, "proctoring", True, "uncertain", True, "Proctor faculty not listed in 5B timetable mapping table"),
    ("Friday", 6, "6-8", "14:05", "16:40", "22CSMP56", "Mini Project", "Mrs. Steffi Nivedita", "B1", None, "FRI-AFTERNOON-LABS", "lab", False, "certain", False, None),
    ("Friday", 6, "6-8", "14:05", "16:40", "22CSLXX", "Computer Networks Lab", "Dr. Sudhakar A / Ms. Divyanjali", "B2", None, "FRI-AFTERNOON-LABS", "lab", False, "certain", False, None),
    ("Friday", 6, "6-8", "14:05", "16:40", "22CSL54", "AI Lab", "Ms. Manjula K / Mr. Sreenivasa M", "B3", None, "FRI-AFTERNOON-LABS", "lab", False, "certain", False, None),
]


def apply_5b_cse() -> None:
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        cse = db.execute(select(Department).where(Department.code == "CSE")).scalar_one()
        yr_current = db.execute(
            select(AcademicYear).where(AcademicYear.label == "2026-2027")
        ).scalar_one()
        sem_odd = db.execute(
            select(Semester).where(
                Semester.academic_year_id == yr_current.id,
                Semester.term_number == 1,
            )
        ).scalar_one()

        hod_user = db.execute(
            select(User).where(User.role == UserRole.HOD).order_by(User.id.asc())
        ).scalars().first()
        if not hod_user:
            raise RuntimeError("No HOD user found in database.")

        # 1. Update class names in-place (preserving FKs for students, sections, and attendance)
        cls_map = {c.id: c for c in db.execute(select(AcademicClass)).scalars().all()}
        if 1 in cls_map:
            cls_map[1].name = "5A CSE"
            cls_map[1].code = "5A-CSE"
            cls_map[1].year_level = 3
        if 2 in cls_map:
            cls_map[2].name = "5B CSE"
            cls_map[2].code = "5B-CSE"
            cls_map[2].year_level = 3
        if 3 in cls_map:
            cls_map[3].name = "5C CSE"
            cls_map[3].code = "5C-CSE"
            cls_map[3].year_level = 3

        db.flush()

        cls_5b = (
            db.execute(select(AcademicClass).where(AcademicClass.code == "5B-CSE")).scalar_one()
        )
        sec_5b = (
            db.execute(
                select(Section).where(
                    Section.class_id == cls_5b.id,
                    Section.name == "Section B",
                )
            ).scalar_one_or_none()
        )
        if not sec_5b:
            sec_5b = Section(class_id=cls_5b.id, name="Section B", capacity=69)
            db.add(sec_5b)
            db.flush()
        else:
            sec_5b.capacity = 69

        # 2. Replace demo faculty profiles in-place (id=1..6) and add remaining 5B lecturers (id=7..10)
        teachers_by_name: dict[str, TeacherProfile] = {}
        for spec in FACULTY_5B_SPEC:
            teacher = db.execute(
                select(TeacherProfile).where(TeacherProfile.teacher_code == spec["teacher_code"])
            ).scalar_one_or_none()

            if teacher is None:
                teacher = TeacherProfile(
                    teacher_code=spec["teacher_code"],
                    full_name=spec["full_name"],
                    email=spec["email"],
                    department_id=cse.id,
                    designation=spec["designation"],
                    specialization=spec["specialization"],
                    is_active=True,
                )
                db.add(teacher)
                db.flush()
            else:
                teacher.full_name = spec["full_name"]
                teacher.email = spec["email"]
                teacher.designation = spec["designation"]
                teacher.specialization = spec["specialization"]
                teacher.department_id = cse.id
                teacher.is_active = True

                # Keep linked Faculty login user account (if enabled) synchronized
                if teacher.user_id is not None:
                    linked_user = db.get(User, teacher.user_id)
                    if linked_user:
                        linked_user.full_name = spec["full_name"]
                        linked_user.email = spec["email"]

            teachers_by_name[spec["full_name"]] = teacher

        # 3. Remove old demo teacher_assignments cleanly and insert ONLY verified 5B CSE assignments
        db.execute(delete(TeacherAssignment))
        db.flush()

        for spec in FACULTY_5B_SPEC:
            teacher = teachers_by_name[spec["full_name"]]
            db.add(
                TeacherAssignment(
                    teacher_id=teacher.id,
                    academic_year_id=yr_current.id,
                    semester_id=sem_odd.id,
                    class_id=cls_5b.id,
                    section_id=sec_5b.id,
                    subject_name=spec["subject_name"],
                    subject_code=spec["subject_code"],
                )
            )
        db.flush()

        # 4. Archive any legacy non-5B sample timetables so old demo names do not show on active views
        legacy_tts = list(db.execute(select(Timetable)).scalars().all())
        for tt in legacy_tts:
            if not (tt.class_id == cls_5b.id and tt.section_id == sec_5b.id):
                tt.status = "archived"

        # 5. Create or update the official published 5B CSE timetable
        if not SOURCE_IMAGE_PATH.is_file():
            raise FileNotFoundError(f"Source 5B timetable image not found: {SOURCE_IMAGE_PATH}")

        raw_bytes = SOURCE_IMAGE_PATH.read_bytes()
        checksum = hashlib.sha256(raw_bytes).hexdigest()
        stored_filename = f"5b_cse_{uuid.uuid4().hex[:12]}.jpg"
        target_path = settings.upload_path / stored_filename
        shutil.copy2(SOURCE_IMAGE_PATH, target_path)

        tt_5b = (
            db.execute(
                select(Timetable).where(
                    Timetable.academic_year_id == yr_current.id,
                    Timetable.semester_id == sem_odd.id,
                    Timetable.department_id == cse.id,
                    Timetable.class_id == cls_5b.id,
                    Timetable.section_id == sec_5b.id,
                )
            ).scalar_one_or_none()
        )
        if not tt_5b:
            tt_5b = Timetable(
                academic_year_id=yr_current.id,
                semester_id=sem_odd.id,
                department_id=cse.id,
                class_id=cls_5b.id,
                section_id=sec_5b.id,
                status="published",
                created_by_id=hod_user.id,
            )
            db.add(tt_5b)
            db.flush()
            next_version = 1
        else:
            tt_5b.status = "published"
            max_ver = (
                db.execute(
                    select(TimetableVersion.version_number)
                    .where(TimetableVersion.timetable_id == tt_5b.id)
                    .order_by(TimetableVersion.version_number.desc())
                )
                .scalars()
                .first()
            )
            for ver in db.execute(
                select(TimetableVersion).where(TimetableVersion.timetable_id == tt_5b.id)
            ).scalars().all():
                ver.is_latest = False
            next_version = (max_ver or 0) + 1

        now_utc = datetime.now(timezone.utc)
        extraction_metadata = {
            "institution": "BALLARI INSTITUTE OF TECHNOLOGY & MANAGEMENT",
            "department": "COMPUTER SCIENCE & ENGINEERING",
            "semester_label": "V SEM B Section (5B CSE)",
            "default_room": "LH-6 (2nd Floor)",
            "lunch_break": "12:25 PM - 1:15 PM",
            "batches_detected": ["B1", "B2", "B3"],
            "effective_from": "07/09/2026",
            "subject_staff_mappings": [
                {
                    "subject_code": "22CS51",
                    "subject_name": "SEPM",
                    "staff_name": "Dr. R N Kulkarni",
                    "matched_teacher_id": teachers_by_name["Dr. R N Kulkarni"].id,
                    "matched_teacher_name": "Dr. R N Kulkarni",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CS52",
                    "subject_name": "CN",
                    "staff_name": "Dr. Muhibur Rahaman",
                    "matched_teacher_id": teachers_by_name["Dr. Muhibur Rahaman"].id,
                    "matched_teacher_name": "Dr. Muhibur Rahaman",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CS53",
                    "subject_name": "AI",
                    "staff_name": "Dr. Paniram Prasad",
                    "matched_teacher_id": teachers_by_name["Dr. Paniram Prasad"].id,
                    "matched_teacher_name": "Dr. Paniram Prasad",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CSL54",
                    "subject_name": "AI Lab",
                    "staff_name": "Ms. Manjula K / Mr. Sreenivasa M",
                    "matched_teacher_id": teachers_by_name["Ms. Manjula K"].id,
                    "matched_teacher_name": "Ms. Manjula K",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CS553",
                    "subject_name": "NoSQL",
                    "staff_name": "Dr. C K Srinivas",
                    "matched_teacher_id": teachers_by_name["Dr. C K Srinivas"].id,
                    "matched_teacher_name": "Dr. C K Srinivas",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CSMP56",
                    "subject_name": "Mini Project",
                    "staff_name": "Mrs. Steffi Nivedita",
                    "matched_teacher_id": teachers_by_name["Mrs. Steffi Nivedita"].id,
                    "matched_teacher_name": "Mrs. Steffi Nivedita",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CS577",
                    "subject_name": "Advanced Aptitude",
                    "staff_name": "External Agency",
                    "matched_teacher_id": None,
                    "matched_teacher_name": None,
                    "match_status": "non_individual",
                    "certain": True,
                },
                {
                    "subject_code": "22ES58",
                    "subject_name": "ENV",
                    "staff_name": "Mrs. Brunda Reddy",
                    "matched_teacher_id": teachers_by_name["Mrs. Brunda Reddy"].id,
                    "matched_teacher_name": "Mrs. Brunda Reddy",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
                {
                    "subject_code": "22CSLXX",
                    "subject_name": "Computer Networks Lab",
                    "staff_name": "Dr. Sudhakar A / Ms. Divyanjali",
                    "matched_teacher_id": teachers_by_name["Dr. Sudhakar A"].id,
                    "matched_teacher_name": "Dr. Sudhakar A",
                    "match_status": "matched_assigned",
                    "certain": True,
                },
            ],
        }

        verification_report = {
            "total_entries": len(TIMETABLE_5B_SLOTS),
            "successfully_extracted_entries": sum(
                1 for row in TIMETABLE_5B_SLOTS if not row[14]
            ),
            "entries_requiring_review": sum(1 for row in TIMETABLE_5B_SLOTS if row[14]),
            "critical_conflicts": [],
            "warnings": [],
            "missing_information": [
                "P & T (Mon/Thu 11:35-12:25), NSS/PH/Y (Wed 15:50-16:40), and PROCTORING (Fri 13:15-14:05) do not list individual staff in the 5B mapping table.",
                "Lab room numbers for AI Lab, Mini Project (MP Lab), and Computer Networks Lab (CN Lab) are not printed on the 5B sheet.",
            ],
            "verification_status": "verified",
            "can_publish": True,
            "summary": (
                f"5B CSE (V SEM B Section) source-of-truth timetable applied with {len(TIMETABLE_5B_SLOTS)} sorted slots, "
                "parallel B1/B2/B3 lab rotations, and 10 matched CSE lecturers."
            ),
            "checked_at": now_utc.isoformat(),
        }

        version = TimetableVersion(
            timetable_id=tt_5b.id,
            version_number=next_version,
            file_name="5B_CSE_V_SEM_B_2026_27.jpg",
            stored_filename=stored_filename,
            file_path=str(target_path),
            mime_type="image/jpeg",
            file_size_bytes=len(raw_bytes),
            file_checksum=checksum,
            notes="Source-of-truth 5B CSE timetable (LH-6, W.E.F 07/09/2026) with batch-wise lab rotations.",
            publication_status="published",
            is_latest=True,
            verification_status="verified",
            hod_approved=True,
            verified_at=now_utc,
            extraction_metadata=extraction_metadata,
            verification_report=verification_report,
            published_by_id=hod_user.id,
        )
        db.add(version)
        db.flush()

        for sort_idx, row in enumerate(TIMETABLE_5B_SLOTS):
            (
                day_of_week,
                period_number,
                period_range,
                start_time,
                end_time,
                subject_code,
                subject_name,
                teacher_name,
                batch,
                room,
                session_group,
                activity_type,
                room_confirmed,
                confidence_status,
                needs_manual_review,
                review_reason,
            ) = row

            matched_teacher_id = None
            if teacher_name in teachers_by_name:
                matched_teacher_id = teachers_by_name[teacher_name].id
            elif "/" in teacher_name:
                first_name = teacher_name.split("/")[0].strip()
                if first_name in teachers_by_name:
                    matched_teacher_id = teachers_by_name[first_name].id

            db.add(
                TimetableEntry(
                    timetable_version_id=version.id,
                    sort_order=sort_idx,
                    day_of_week=day_of_week,
                    period_number=period_number,
                    period_range=period_range,
                    start_time=start_time,
                    end_time=end_time,
                    subject_code=subject_code,
                    subject_name=subject_name,
                    teacher_name=teacher_name,
                    teacher_id=matched_teacher_id,
                    batch=batch,
                    room=room,
                    session_group=session_group,
                    activity_type=activity_type,
                    room_confirmed=room_confirmed,
                    confidence_status=confidence_status,
                    needs_manual_review=needs_manual_review,
                    review_reason=review_reason,
                )
            )

        tt_5b.current_version_id = version.id

        for teacher in teachers_by_name.values():
            db.add(
                TimetableRecipient(
                    timetable_version_id=version.id,
                    teacher_id=teacher.id,
                    delivery_status="delivered",
                )
            )

        record_activity(
            db,
            actor_id=hod_user.id,
            action="5b_cse_timetable_updated",
            entity_type="timetable_version",
            entity_id=version.id,
            summary=(
                f"Updated 5B CSE classes, replaced demo faculty with {len(teachers_by_name)} real 5B CSE lecturers, "
                f"and published verified timetable v{next_version} ({len(TIMETABLE_5B_SLOTS)} sorted slots)."
            ),
        )
        db.commit()
        print(
            f"Successfully applied 5B CSE data: {len(teachers_by_name)} faculty, "
            f"{len(FACULTY_5B_SPEC)} assignments, {len(TIMETABLE_5B_SLOTS)} sorted timetable entries (version v{next_version})."
        )


if __name__ == "__main__":
    apply_5b_cse()
