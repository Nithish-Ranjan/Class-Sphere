"""Phase 4 Feature 3 tests: Class Log real attendance counts, timetable linkage, and audited notes."""

import json

from tests.test_hod_api import VALID_PNG_BYTES, _login_hod, _valid_entries_for_sec_a


def test_class_log_real_attendance_counts_and_audited_notes(client, seeded_context):
    hod_headers = {"Authorization": f"Bearer {_login_hod(client).json()['access_token']}"}
    faculty_items = client.get("/api/v1/faculty", headers=hod_headers).json()["items"]
    t_alice = next(t for t in faculty_items if t["teacher_code"] == "FAC-001")
    t_bob = next(t for t in faculty_items if t["teacher_code"] == "FAC-002")

    assert client.post(
        f"/api/v1/faculty/{t_alice['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    ).status_code == 200
    assert client.post(
        f"/api/v1/faculty/{t_bob['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    ).status_code == 200

    assert client.post(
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
    ).status_code == 200

    assert client.post(
        "/api/v1/students",
        json={
            "student_code": "STU-LOG-1",
            "full_name": "Class Log Student",
            "email": "logstu@classsphere.edu",
            "password": "StudentPass123!",
            "academic_year_id": seeded_context["year"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_a"].id,
        },
        headers=hod_headers,
    ).status_code == 201

    alice_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@classsphere.edu", "password": "FacultyPass123!"},
    ).json()["access_token"]
    bob_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@classsphere.edu", "password": "FacultyPass123!"},
    ).json()["access_token"]
    alice_headers = {"Authorization": f"Bearer {alice_tok}"}
    bob_headers = {"Authorization": f"Bearer {bob_tok}"}

    # Start session for Alice's timetable slot (1 pending/manual-review student initially)
    tt_alice = client.get("/api/v1/faculty-portal/timetable", headers=alice_headers).json()
    entry_id = tt_alice["slots"][0]["entry_id"]
    sess = client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": entry_id},
        headers=alice_headers,
    ).json()

    # Open session appears in Class Log with real counts & scheduled_info
    logs_open = client.get("/api/v1/faculty-portal/class-log", headers=alice_headers).json()
    assert logs_open["total"] == 1
    row = logs_open["items"][0]
    assert row["session_status"] == "open"
    assert row["present_count"] == 0
    assert row["manual_review_count"] == 1
    assert "Monday" in row["scheduled_info"]

    # Bob cannot add a note to Alice's session (403)
    assert (
        client.post(
            "/api/v1/faculty-portal/class-log/notes",
            json={"attendance_session_id": sess["id"], "note_text": "Unauthorized"},
            headers=bob_headers,
        ).status_code
        == 403
    )

    # Alice adds & edits a class note with audit trail
    note = client.post(
        "/api/v1/faculty-portal/class-log/notes",
        json={
            "attendance_session_id": sess["id"],
            "note_text": "Covered Divide & Conquer recurrence trees.",
        },
        headers=alice_headers,
    )
    assert note.status_code == 201
    note_id = note.json()["id"]
    assert note.json()["created_by_name"] == "Prof. Alice Sharma"

    edited = client.patch(
        f"/api/v1/faculty-portal/class-log/notes/{note_id}",
        json={"note_text": "Covered Merge Sort & Master Theorem."},
        headers=alice_headers,
    )
    assert edited.status_code == 200
    assert edited.json()["note_text"] == "Covered Merge Sort & Master Theorem."
    assert edited.json()["updated_by_name"] == "Prof. Alice Sharma"

    # Bob cannot edit Alice's note (403)
    assert (
        client.patch(
            f"/api/v1/faculty-portal/class-log/notes/{note_id}",
            json={"note_text": "Tamper attempt"},
            headers=bob_headers,
        ).status_code
        == 403
    )

    # Close session & review manually -> Class Log transitions to 'completed' with Present=1
    client.post(f"/api/v1/attendance/sessions/{sess['id']}/close", headers=alice_headers)
    rec_id = sess["records"][0]["id"]
    client.patch(
        f"/api/v1/attendance/records/{rec_id}/review",
        json={"final_status": "present", "correction_reason": "Manual roster check"},
        headers=alice_headers,
    )
    logs_done = client.get("/api/v1/faculty-portal/class-log", headers=alice_headers).json()
    done_row = logs_done["items"][0]
    assert done_row["session_status"] == "completed"
    assert done_row["present_count"] == 1
    assert done_row["absent_count"] == 0
    assert len(done_row["notes"]) == 1
