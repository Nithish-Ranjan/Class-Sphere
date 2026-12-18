"""Step C integration tests: Faculty portal permissions, HOD login provisioning, and timetable scoping."""

import json

from tests.test_hod_api import VALID_PNG_BYTES, _login_hod, _valid_entries_for_sec_a


def test_faculty_portal_enable_login_permissions_and_hod_timetable_scoping(client, seeded_context):
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    faculty_items = client.get("/api/v1/faculty", headers=hod_headers).json()["items"]
    t1 = next(t for t in faculty_items if t["teacher_code"] == "FAC-001")  # Prof. Alice Sharma
    t2 = next(t for t in faculty_items if t["teacher_code"] == "FAC-002")  # Dr. Bob Nair

    # 1. HOD enables portal login for Alice & Bob
    p1 = client.post(
        f"/api/v1/faculty/{t1['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    )
    assert p1.status_code == 200
    assert p1.json()["email"] == "alice@classsphere.edu"

    # Duplicate provisioning rejected with 409
    assert (
        client.post(
            f"/api/v1/faculty/{t1['id']}/enable-login",
            json={"password": "FacultyPass123!"},
            headers=hod_headers,
        ).status_code
        == 409
    )

    p2 = client.post(
        f"/api/v1/faculty/{t2['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    )
    assert p2.status_code == 200

    # 2. Alice signs in and gets clean Faculty role token
    alice_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@classsphere.edu", "password": "FacultyPass123!"},
    )
    assert alice_login.status_code == 200
    assert alice_login.json()["user"]["role"] == "teacher"
    alice_headers = {"Authorization": f"Bearer {alice_login.json()['access_token']}"}

    # Role boundaries enforced
    assert client.get("/api/v1/dashboard/overview", headers=alice_headers).status_code == 403
    assert client.get("/api/v1/students", headers=alice_headers).status_code == 403
    assert client.get("/api/v1/students/me", headers=alice_headers).status_code == 403
    assert client.get("/api/v1/faculty-portal/dashboard", headers=hod_headers).status_code == 403

    # 3. Before HOD publishes timetable, Alice sees clear configuration message & 0 fabricated slots
    tt_before = client.get("/api/v1/faculty-portal/timetable", headers=alice_headers)
    assert tt_before.status_code == 200
    assert tt_before.json()["slots"] == []
    assert tt_before.json()["configuration_message"] is not None
    assert "HOD" in tt_before.json()["configuration_message"]

    # 4. HOD publishes verified timetable for Section A (has 1 slot for Alice and 1 slot for Bob)
    pub = client.post(
        "/api/v1/timetables/publish",
        data={
            "academic_year_id": str(seeded_context["year"].id),
            "semester_id": str(seeded_context["sem1"].id),
            "department_id": str(seeded_context["dept"].id),
            "class_id": str(seeded_context["cls_y2"].id),
            "section_id": str(seeded_context["sec_a"].id),
            "hod_approved": "true",
            "entries_json": json.dumps(_valid_entries_for_sec_a()),
        },
        files={"file": ("sec_a_tt.png", VALID_PNG_BYTES, "image/png")},
        headers=hod_headers,
    )
    assert pub.status_code == 200

    # 5. Alice sees ONLY her Algorithms slot (never Bob's DBMS slot!)
    tt_alice = client.get("/api/v1/faculty-portal/timetable", headers=alice_headers)
    assert tt_alice.status_code == 200
    alice_slots = tt_alice.json()["slots"]
    assert len(alice_slots) == 1
    assert alice_slots[0]["subject_name"] == "Algorithms"
    assert alice_slots[0]["class_code"] == "CSE-Y2"
    assert alice_slots[0]["section_name"] == "Section A"
    assert tt_alice.json()["configuration_message"] is None

    # 6. Dashboard loads real metrics and assignments cleanly
    dash_alice = client.get("/api/v1/faculty-portal/dashboard", headers=alice_headers)
    assert dash_alice.status_code == 200
    assert dash_alice.json()["teacher_code"] == "FAC-001"
    assert dash_alice.json()["assigned_subjects_count"] == 2
