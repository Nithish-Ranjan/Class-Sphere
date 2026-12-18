"""Phase 4 Features 4-8 tests: Notifications, Student/Faculty SOS, Emergency Contacts, Profile & Dashboard."""

import json

from tests.test_hod_api import VALID_PNG_BYTES, _login_hod, _valid_entries_for_sec_a


def test_notifications_sos_emergency_contacts_and_faculty_profile(client, seeded_context):
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    faculty_items = client.get("/api/v1/faculty", headers=hod_headers).json()["items"]
    t_alice = next(t for t in faculty_items if t["teacher_code"] == "FAC-001")  # Section A
    t_carol = next(t for t in faculty_items if t["teacher_code"] == "FAC-003")  # Section B

    assert client.post(
        f"/api/v1/faculty/{t_alice['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    ).status_code == 200
    carol_prov = client.post(
        f"/api/v1/faculty/{t_carol['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    )
    assert carol_prov.status_code == 200
    carol_user_id = carol_prov.json()["user_id"]

    # Register two students in Section A
    for code, name, email in [
        ("STU-SOS-1", "Emergency Student One", "sos1@classsphere.edu"),
        ("STU-SOS-2", "Emergency Student Two", "sos2@classsphere.edu"),
    ]:
        assert (
            client.post(
                "/api/v1/students",
                json={
                    "student_code": code,
                    "full_name": name,
                    "email": email,
                    "password": "StudentPass123!",
                    "academic_year_id": seeded_context["year"].id,
                    "department_id": seeded_context["dept"].id,
                    "class_id": seeded_context["cls_y2"].id,
                    "section_id": seeded_context["sec_a"].id,
                },
                headers=hod_headers,
            ).status_code
            == 201
        )

    def _headers(email: str, pwd: str):
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": pwd},
        ).json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}

    alice_h = _headers("alice@classsphere.edu", "FacultyPass123!")
    carol_h = _headers("carol@classsphere.edu", "FacultyPass123!")
    stu1_h = _headers("sos1@classsphere.edu", "StudentPass123!")
    stu2_h = _headers("sos2@classsphere.edu", "StudentPass123!")

    # 1. HOD designates Carol as a departmental Emergency Contact (students cannot: 403)
    assert (
        client.post(
            "/api/v1/sos/emergency-contacts",
            json={"user_id": carol_user_id, "role_label": "Safety Coordinator"},
            headers=stu1_h,
        ).status_code
        == 403
    )
    ec_res = client.post(
        "/api/v1/sos/emergency-contacts",
        json={"user_id": carol_user_id, "role_label": "Safety Coordinator"},
        headers=hod_headers,
    )
    assert ec_res.status_code == 201

    # 2. Timetable publish triggers real hod_announcement notification to portal-enabled Alice
    assert (
        client.post(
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
            files={"file": ("tt.png", VALID_PNG_BYTES, "image/png")},
            headers=hod_headers,
        ).status_code
        == 200
    )

    alice_notifs = client.get("/api/v1/notifications", headers=alice_h).json()
    assert alice_notifs["unread_count"] == 1
    assert alice_notifs["items"][0]["notification_type"] == "hod_announcement"

    # Cross-user notification access blocked (403)
    assert (
        client.post(
            f"/api/v1/notifications/{alice_notifs['items'][0]['id']}/read",
            headers=stu1_h,
        ).status_code
        == 403
    )

    # 3. Student 1 submits SOS -> persists & creates real notifications for Alice (assigned faculty), HOD, and Carol (EC)
    s_sos = client.post(
        "/api/v1/sos/student",
        json={
            "emergency_category": "Medical Emergency",
            "description": "Student fainted near Lab 2 corridor.",
        },
        headers=stu1_h,
    )
    assert s_sos.status_code == 201
    inc_id = s_sos.json()["id"]
    assert s_sos.json()["status"] == "open"
    assert s_sos.json()["recipient_count"] == 3  # Alice + HOD + Carol

    # Student 1 sees their SOS; Student 2 CANNOT see Student 1's SOS (403)
    assert len(client.get("/api/v1/sos", headers=stu1_h).json()["items"]) == 1
    assert client.get(f"/api/v1/sos/{inc_id}", headers=stu2_h).status_code == 403

    # Student 1 CANNOT acknowledge or resolve their own SOS (403)
    assert client.post(f"/api/v1/sos/{inc_id}/acknowledge", headers=stu1_h).status_code == 403
    assert (
        client.post(
            f"/api/v1/sos/{inc_id}/resolve",
            json={"resolution_details": "Self close"},
            headers=stu1_h,
        ).status_code
        == 403
    )

    # Dashboard shows live unread notifications (2) & unresolved SOS (1) for Alice
    dash_alice = client.get("/api/v1/faculty-portal/dashboard", headers=alice_h).json()
    assert dash_alice["important_notifications_count"] == 2
    assert dash_alice["unresolved_sos_count"] == 1

    # Alice acknowledges Student SOS -> updates status & notifies Student 1
    ack = client.post(f"/api/v1/sos/{inc_id}/acknowledge", headers=alice_h)
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_by_name"] == "Prof. Alice Sharma"

    # HOD resolves Student SOS with resolution notes -> notifies Student 1
    res = client.post(
        f"/api/v1/sos/{inc_id}/resolve",
        json={"resolution_details": "First aid provided by campus medical desk."},
        headers=hod_headers,
    )
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"
    assert res.json()["resolved_by_name"] == "Dr. Test HOD"

    stu1_notifs = client.get("/api/v1/notifications", headers=stu1_h).json()
    assert stu1_notifs["unread_count"] == 2  # ack + resolve updates
    assert stu1_notifs["items"][0]["acknowledgement_status"] == "resolved"

    # Mark notification read -> persists across requests
    read_one = client.post(
        f"/api/v1/notifications/{stu1_notifs['items'][0]['id']}/read",
        headers=stu1_h,
    )
    assert read_one.status_code == 200
    assert read_one.json()["is_read"] is True
    assert client.get("/api/v1/notifications", headers=stu1_h).json()["unread_count"] == 1

    # 4. Faculty submits SOS -> reaches HOD + Carol (not Student 1!)
    f_sos = client.post(
        "/api/v1/sos/faculty",
        json={"emergency_category": "Equipment Hazard", "description": "Projector power spark in Room 101"},
        headers=alice_h,
    )
    assert f_sos.status_code == 201
    f_inc_id = f_sos.json()["id"]
    assert f_sos.json()["sender_role"] == "teacher"
    assert client.get(f"/api/v1/sos/{f_inc_id}", headers=stu1_h).status_code == 403
    assert client.get(f"/api/v1/sos/{f_inc_id}", headers=hod_headers).status_code == 200
    assert client.get(f"/api/v1/sos/{f_inc_id}", headers=carol_h).status_code == 200

    # 5. Faculty Profile read & safe personal update (cannot change role/assignments)
    prof = client.get("/api/v1/faculty-portal/profile", headers=alice_h)
    assert prof.status_code == 200
    assert prof.json()["teacher_code"] == "FAC-001"
    assert len(prof.json()["assignments"]) == 2

    upd = client.patch(
        "/api/v1/faculty-portal/profile",
        json={"full_name": "Prof. Alice S. Sharma", "specialization": "Algorithms & AI"},
        headers=alice_h,
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Prof. Alice S. Sharma"
    assert upd.json()["specialization"] == "Algorithms & AI"
    assert upd.json()["role"] == "teacher"
