"""Integration tests for HOD Add Faculty, management, and Faculty Portal integration."""

from datetime import date
import json

from app.models.academic import AcademicClass, Section
from app.models.attendance import AttendanceSession
from tests.test_hod_api import VALID_PNG_BYTES, _login_hod


def _setup_5b_cse(db_session, seeded_context):
    """Add 5B CSE class and Section B under CSE in the isolated test DB."""
    cls_5b = AcademicClass(
        department_id=seeded_context["dept"].id,
        name="5B CSE",
        code="5B-CSE",
        year_level=3,
    )
    db_session.add(cls_5b)
    db_session.flush()

    sec_5b_b = Section(class_id=cls_5b.id, name="Section B", capacity=69)
    db_session.add(sec_5b_b)
    db_session.commit()
    return cls_5b, sec_5b_b


def test_add_faculty_login_profile_assignments_and_existing_records_intact(
    client, db_session, seeded_context
):
    cls_5b, sec_5b_b = _setup_5b_cse(db_session, seeded_context)
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    # Baseline count of seeded active faculty
    before_list = client.get("/api/v1/faculty", headers=hod_headers)
    assert before_list.status_code == 200
    assert before_list.json()["total"] == 3

    # 1. HOD adds a new lecturer assigned to 5B CSE Section B
    create_payload = {
        "full_name": "Dr. Kavitha Rao",
        "teacher_code": "fac-cse-501",
        "email": "Kavitha.Rao@ClassSphere.edu",
        "phone_number": "+91 98765 43210",
        "department_id": seeded_context["dept"].id,
        "designation": "Lecturer",
        "specialization": "Distributed Systems",
        "password": "FacultySecret!23",
        "assignments": [
            {
                "academic_year_id": seeded_context["year"].id,
                "semester_id": seeded_context["sem1"].id,
                "class_id": cls_5b.id,
                "section_id": sec_5b_b.id,
                "subject_name": "Distributed Systems",
                "subject_code": "22CS57",
            }
        ],
    }
    create_res = client.post("/api/v1/faculty", json=create_payload, headers=hod_headers)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["teacher_code"] == "FAC-CSE-501"
    assert created["email"] == "kavitha.rao@classsphere.edu"
    assert created["phone_number"] == "+91 98765 43210"
    assert created["designation"] == "Lecturer"
    assert created["specialization"] == "Distributed Systems"
    assert created["has_portal_account"] is True
    assert created["is_active"] is True
    assert len(created["assignments"]) == 1
    assert created["assignments"][0]["class_code"] == "5B-CSE"
    assert created["assignments"][0]["section_name"] == "Section B"
    assert created["assignments"][0]["subject_name"] == "Distributed Systems"

    # 2. HOD faculty list refresh includes new lecturer and keeps all 3 existing faculty intact
    after_list = client.get("/api/v1/faculty", headers=hod_headers)
    assert after_list.status_code == 200
    assert after_list.json()["total"] == 4
    codes = {t["teacher_code"] for t in after_list.json()["items"]}
    assert codes == {"FAC-001", "FAC-002", "FAC-003", "FAC-CSE-501"}

    # 3. Available in recipient detection / timetable dropdowns for 5B CSE Section B
    recipients_res = client.get(
        "/api/v1/timetables/recipients",
        params={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": cls_5b.id,
            "section_id": sec_5b_b.id,
        },
        headers=hod_headers,
    )
    assert recipients_res.status_code == 200
    assert recipients_res.json()["recipient_count"] == 1
    assert recipients_res.json()["recipients"][0]["teacher_code"] == "FAC-CSE-501"

    # 4. New lecturer logs in through the Faculty Portal
    wrong_portal = client.post(
        "/api/v1/auth/login",
        json={
            "email": "kavitha.rao@classsphere.edu",
            "password": "FacultySecret!23",
            "portal": "hod",
        },
    )
    assert wrong_portal.status_code == 403

    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "kavitha.rao@classsphere.edu",
            "password": "FacultySecret!23",
            "portal": "teacher",
        },
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "teacher"
    faculty_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Role boundary: teacher cannot call HOD faculty creation
    assert (
        client.post("/api/v1/faculty", json=create_payload, headers=faculty_headers).status_code
        == 403
    )

    # 5. Faculty profile displays exact details & assignments
    profile_res = client.get("/api/v1/faculty-portal/profile", headers=faculty_headers)
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["full_name"] == "Dr. Kavitha Rao"
    assert profile["teacher_code"] == "FAC-CSE-501"
    assert profile["email"] == "kavitha.rao@classsphere.edu"
    assert profile["phone_number"] == "+91 98765 43210"
    assert profile["designation"] == "Lecturer"
    assert profile["specialization"] == "Distributed Systems"
    assert profile["role"] == "teacher"
    assert len(profile["assignments"]) == 1
    assert profile["assignments"][0]["class_name"] == "5B CSE"
    assert profile["assignments"][0]["section_name"] == "Section B"

    # 6. Timetable does NOT invent slots before publication
    tt_before = client.get("/api/v1/faculty-portal/timetable", headers=faculty_headers)
    assert tt_before.status_code == 200
    assert tt_before.json()["slots"] == []
    assert tt_before.json()["configuration_message"] is not None

    # 7. When HOD publishes a 5B CSE timetable containing the lecturer, actual slot appears
    entries = [
        {
            "sort_order": 0,
            "day_of_week": "Monday",
            "period_number": 1,
            "start_time": "09:00",
            "end_time": "10:00",
            "subject_name": "Distributed Systems",
            "subject_code": "22CS57",
            "teacher_name": "Dr. Kavitha Rao",
            "room": "LH-5B",
            "confidence_status": "certain",
            "needs_manual_review": False,
        }
    ]
    pub_res = client.post(
        "/api/v1/timetables/publish",
        data={
            "academic_year_id": str(seeded_context["year"].id),
            "semester_id": str(seeded_context["sem1"].id),
            "department_id": str(seeded_context["dept"].id),
            "class_id": str(cls_5b.id),
            "section_id": str(sec_5b_b.id),
            "hod_approved": "true",
            "entries_json": json.dumps(entries),
        },
        files={"file": ("5b_tt.png", VALID_PNG_BYTES, "image/png")},
        headers=hod_headers,
    )
    assert pub_res.status_code == 200

    tt_after = client.get("/api/v1/faculty-portal/timetable", headers=faculty_headers)
    assert tt_after.status_code == 200
    assert len(tt_after.json()["slots"]) == 1
    assert tt_after.json()["slots"][0]["subject_name"] == "Distributed Systems"
    assert tt_after.json()["slots"][0]["class_code"] == "5B-CSE"


def test_duplicate_faculty_id_and_email_rejection(client, seeded_context):
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    # Duplicate Faculty ID (case-insensitive against FAC-001)
    dup_code_res = client.post(
        "/api/v1/faculty",
        json={
            "full_name": "Prof. New Person",
            "teacher_code": "fac-001",
            "email": "unique.person@classsphere.edu",
            "department_id": seeded_context["dept"].id,
            "designation": "Assistant Professor",
            "password": "ValidPassword123!",
            "assignments": [],
        },
        headers=hod_headers,
    )
    assert dup_code_res.status_code == 409
    assert "Faculty ID" in dup_code_res.json()["detail"]

    # Duplicate email against existing TeacherProfile (case-insensitive)
    dup_email_teacher = client.post(
        "/api/v1/faculty",
        json={
            "full_name": "Prof. Duplicate Email",
            "teacher_code": "FAC-998",
            "email": "ALICE@CLASSSPHERE.EDU",
            "department_id": seeded_context["dept"].id,
            "designation": "Assistant Professor",
            "password": "ValidPassword123!",
            "assignments": [],
        },
        headers=hod_headers,
    )
    assert dup_email_teacher.status_code == 409
    assert "email" in dup_email_teacher.json()["detail"].lower()

    # Duplicate email against existing User account (teacher.test@classsphere.edu)
    dup_email_user = client.post(
        "/api/v1/faculty",
        json={
            "full_name": "Prof. Existing User Email",
            "teacher_code": "FAC-999",
            "email": "teacher.test@classsphere.edu",
            "department_id": seeded_context["dept"].id,
            "designation": "Assistant Professor",
            "password": "ValidPassword123!",
            "assignments": [],
        },
        headers=hod_headers,
    )
    assert dup_email_user.status_code == 409
    assert "email" in dup_email_user.json()["detail"].lower()


def test_edit_assign_status_and_attendance_deletion_protection(
    client, db_session, seeded_context
):
    cls_5b, sec_5b_b = _setup_5b_cse(db_session, seeded_context)
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    # Create faculty member with no initial assignments
    create_res = client.post(
        "/api/v1/faculty",
        json={
            "full_name": "Mr.Arjun Mehta",
            "teacher_code": "FAC-CSE-502",
            "email": "arjun.mehta@classsphere.edu",
            "phone_number": "9988776655",
            "department_id": seeded_context["dept"].id,
            "designation": "Assistant Professor",
            "specialization": "Cloud Computing",
            "password": "InitialPass!23",
            "assignments": [],
        },
        headers=hod_headers,
    )
    assert create_res.status_code == 201
    teacher_id = create_res.json()["id"]

    # 1. Edit details (including email sync to linked user)
    edit_res = client.patch(
        f"/api/v1/faculty/{teacher_id}",
        json={
            "full_name": "Dr. Arjun Mehta",
            "email": "dr.arjun@classsphere.edu",
            "phone_number": "+91 99887 76655",
            "designation": "Associate Professor",
            "specialization": "Cloud & Edge Computing",
        },
        headers=hod_headers,
    )
    assert edit_res.status_code == 200
    edited = edit_res.json()
    assert edited["full_name"] == "Dr. Arjun Mehta"
    assert edited["email"] == "dr.arjun@classsphere.edu"
    assert edited["designation"] == "Associate Professor"

    # 2. Assign subjects and classes (5B CSE Section B)
    assign_res = client.put(
        f"/api/v1/faculty/{teacher_id}/assignments",
        json={
            "assignments": [
                {
                    "academic_year_id": seeded_context["year"].id,
                    "semester_id": seeded_context["sem1"].id,
                    "class_id": cls_5b.id,
                    "section_id": sec_5b_b.id,
                    "subject_name": "Cloud Architecture",
                    "subject_code": "22CS58",
                }
            ]
        },
        headers=hod_headers,
    )
    assert assign_res.status_code == 200
    assert len(assign_res.json()["assignments"]) == 1
    assert assign_res.json()["assignments"][0]["subject_name"] == "Cloud Architecture"

    # 3. Deactivate account -> login blocked & hidden from default active dropdown list, visible with include_inactive=true
    deact_res = client.patch(
        f"/api/v1/faculty/{teacher_id}/status",
        json={"is_active": False},
        headers=hod_headers,
    )
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"email": "dr.arjun@classsphere.edu", "password": "InitialPass!23"},
    )
    assert blocked_login.status_code == 403

    active_only = client.get("/api/v1/faculty", headers=hod_headers).json()
    assert all(t["id"] != teacher_id for t in active_only["items"])

    with_inactive = client.get(
        "/api/v1/faculty", params={"include_inactive": True}, headers=hod_headers
    ).json()
    assert any(t["id"] == teacher_id and t["is_active"] is False for t in with_inactive["items"])

    # 4. Reactivate account -> login restored
    react_res = client.patch(
        f"/api/v1/faculty/{teacher_id}/status",
        json={"is_active": True},
        headers=hod_headers,
    )
    assert react_res.status_code == 200
    assert react_res.json()["is_active"] is True

    ok_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "dr.arjun@classsphere.edu",
            "password": "InitialPass!23",
            "portal": "teacher",
        },
    )
    assert ok_login.status_code == 200

    # 5. Historical attendance protection: create AttendanceSession -> DELETE must return 409 Conflict
    session_row = AttendanceSession(
        faculty_id=teacher_id,
        academic_year_id=seeded_context["year"].id,
        semester_id=seeded_context["sem1"].id,
        department_id=seeded_context["dept"].id,
        class_id=cls_5b.id,
        section_id=sec_5b_b.id,
        subject_name="Cloud Architecture",
        subject_code="22CS58",
        session_date=date(2026, 12, 18),
        status="closed",
    )
    db_session.add(session_row)
    db_session.commit()

    del_res = client.delete(f"/api/v1/faculty/{teacher_id}", headers=hod_headers)
    assert del_res.status_code == 409
    assert "historical attendance" in del_res.json()["detail"].lower()

    detail_res = client.get(f"/api/v1/faculty/{teacher_id}", headers=hod_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["attendance_sessions_count"] == 1
