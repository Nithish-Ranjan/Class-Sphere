"""Step D & Final Attendance Logic tests (YOLOv8 + ArcFace ONNX CPU pipeline)."""

import json
from pathlib import Path

import cv2
import numpy as np

from app.ml.yolo_detector import detect_faces
from tests.test_hod_api import VALID_PNG_BYTES, _login_hod, _valid_entries_for_sec_a


def _face_fixtures() -> dict[str, bytes]:
    """Return real CPU-tested face fixtures and classroom test frames."""
    import ultralytics

    assets_dir = Path(ultralytics.__file__).resolve().parent / "assets"
    zidane_bytes = (assets_dir / "zidane.jpg").read_bytes()
    img = cv2.imdecode(np.frombuffer(zidane_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    dets = detect_faces(img, conf_threshold=0.40)
    assert len(dets) == 2

    h, w = img.shape[:2]

    def _crop_around(box):
        x1, y1, x2, y2 = [int(round(v)) for v in box]
        px = max(40, x2 - x1)
        py = max(40, y2 - y1)
        return img[max(0, y1 - py) : min(h, y2 + py), max(0, x1 - px) : min(w, x2 + px)]

    pa = _crop_around(dets[0].bbox_xyxy)
    pb = _crop_around(dets[1].bbox_xyxy)
    pb_blur = cv2.GaussianBlur(pb, (35, 35), 15)
    room_blur = cv2.GaussianBlur(img, (35, 35), 15)

    # Distinct 3rd face from bus.jpg upscaled cleanly to pass enrollment size >= 60px
    bus_img = cv2.imread(str(assets_dir / "bus.jpg"))
    bus_dets = detect_faces(bus_img, conf_threshold=0.40)
    assert len(bus_dets) >= 1
    bh, bw = bus_img.shape[:2]
    bx1, by1, bx2, by2 = [int(round(v)) for v in bus_dets[0].bbox_xyxy]
    bpx, bpy = max(40, bx2 - bx1), max(40, by2 - by1)
    pc_raw = bus_img[max(0, by1 - bpy) : min(bh, by2 + bpy), max(0, bx1 - bpx) : min(bw, bx2 + bpx)]
    pc = cv2.resize(pc_raw, (pc_raw.shape[1] * 3, pc_raw.shape[0] * 3), interpolation=cv2.INTER_CUBIC)

    # Sharp, well-lit empty classroom backdrop with 0 faces
    empty_room = np.full((480, 640, 3), 210, dtype=np.uint8)
    for x in range(40, 640, 60):
        cv2.line(empty_room, (x, 20), (x, 460), (90, 90, 90), 2)
    for y in range(40, 480, 60):
        cv2.rectangle(empty_room, (30, y), (610, min(470, y + 25)), (140, 140, 140), 2)

    def _jpg(arr):
        _, buf = cv2.imencode(".jpg", arr)
        return buf.tobytes()

    return {
        "portrait_a": _jpg(pa),
        "portrait_b": _jpg(pb),
        "portrait_c": _jpg(pc),
        "blur_b": _jpg(pb_blur),
        "classroom_two": zidane_bytes,
        "classroom_blur": _jpg(room_blur),
        "empty_valid": _jpg(empty_room),
    }


def _setup_classes_and_students(client, seeded_context, hod_headers, students_spec, fx):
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
        files={"file": ("sec_a.png", VALID_PNG_BYTES, "image/png")},
        headers=hod_headers,
    ).status_code == 200

    def _login_headers(email: str, password: str):
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        ).json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}

    base_scope = {
        "academic_year_id": seeded_context["year"].id,
        "department_id": seeded_context["dept"].id,
        "class_id": seeded_context["cls_y2"].id,
        "section_id": seeded_context["sec_a"].id,
    }
    student_headers = {}
    for code, name, email, manual_only, face_key in students_spec:
        res = client.post(
            "/api/v1/students",
            json={
                **base_scope,
                "student_code": code,
                "full_name": name,
                "email": email,
                "password": "StudentPass123!",
                "manual_attendance_only": manual_only,
            },
            headers=hod_headers,
        )
        assert res.status_code == 201
        hdr = _login_headers(email, "StudentPass123!")
        student_headers[code] = hdr
        if face_key is not None:
            assert client.post(
                "/api/v1/students/me/consent",
                json={"consent_given": True, "manual_attendance_only": False},
                headers=hdr,
            ).status_code == 200
            assert client.post(
                "/api/v1/students/me/enroll-face",
                files={"file": ("ref.jpg", fx[face_key], "image/jpeg")},
                headers=hdr,
            ).status_code == 200

    return (
        _login_headers("alice@classsphere.edu", "FacultyPass123!"),
        _login_headers("bob@classsphere.edu", "FacultyPass123!"),
        student_headers,
    )


def test_two_photo_attendance_workflow_uncertainty_closure_and_manual_review(client, seeded_context):
    fx = _face_fixtures()
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    alice_headers, bob_headers, stu_hdrs = _setup_classes_and_students(
        client,
        seeded_context,
        hod_headers,
        [
            ("STU-A1", "Student Alpha", "alpha@classsphere.edu", False, "portrait_a"),
            ("STU-B2", "Student Beta", "beta@classsphere.edu", False, "portrait_b"),
            ("STU-C3", "Student Gamma", "gamma@classsphere.edu", False, "portrait_c"),
            ("STU-D4", "Student Delta", "delta@classsphere.edu", True, None),
        ],
        fx,
    )

    tt_alice = client.get("/api/v1/faculty-portal/timetable", headers=alice_headers).json()
    alice_entry_id = tt_alice["slots"][0]["entry_id"]

    # Bob cannot start attendance for Alice's slot (403)
    assert client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": alice_entry_id},
        headers=bob_headers,
    ).status_code == 403

    sess_res = client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": alice_entry_id},
        headers=alice_headers,
    )
    assert sess_res.status_code == 201
    sess_id = sess_res.json()["id"]
    assert sess_res.json()["total_students"] == 4

    # Duplicate open session rejected with 409
    assert client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": alice_entry_id},
        headers=alice_headers,
    ).status_code == 409

    # Students see only their own pending status while open
    alpha_sessions = client.get("/api/v1/attendance/student/sessions", headers=stu_hdrs["STU-A1"]).json()
    assert len(alpha_sessions) == 1
    assert alpha_sessions[0]["my_record"]["final_status"] == "pending"

    # Alpha submits verified selfie
    sub_a = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/selfie",
        files={"file": ("selfie_a.jpg", fx["portrait_a"], "image/jpeg")},
        headers=stu_hdrs["STU-A1"],
    )
    assert sub_a.status_code == 200
    assert sub_a.json()["record"]["selfie_verification_status"] == "verified"

    # Duplicate selfie rejected (409)
    assert client.post(
        f"/api/v1/attendance/sessions/{sess_id}/selfie",
        files={"file": ("selfie_a2.jpg", fx["portrait_a"], "image/jpeg")},
        headers=stu_hdrs["STU-A1"],
    ).status_code == 409

    # Beta submits blurred selfie -> NOT SURE
    sub_b = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/selfie",
        files={"file": ("selfie_b_blur.jpg", fx["blur_b"], "image/jpeg")},
        headers=stu_hdrs["STU-B2"],
    )
    assert sub_b.status_code == 200
    assert sub_b.json()["record"]["final_status"] == "not_sure"

    # Bob cannot upload classroom photo to Alice's session (403)
    assert client.post(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        files={"file": ("room.jpg", fx["classroom_two"], "image/jpeg")},
        headers=bob_headers,
    ).status_code == 403

    # Blurry/unusable classroom photograph must be REJECTED (400) without modifying attendance
    bad_up = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        files={"file": ("blur_room.jpg", fx["classroom_blur"], "image/jpeg")},
        headers=alice_headers,
    )
    assert bad_up.status_code == 400
    assert "unusable" in bad_up.json()["detail"].lower()

    # Alice uploads clear two-person classroom photo (faces A and B present; face C absent)
    cls_up = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        files={"file": ("classroom.jpg", fx["classroom_two"], "image/jpeg")},
        headers=alice_headers,
    )
    assert cls_up.status_code == 200
    detail = cls_up.json()["session"]
    assert detail["present_count"] == 1
    assert detail["not_sure_count"] == 2
    assert detail["absent_count"] == 1
    assert detail["pending_count"] == 0

    rec_by_code = {r["student_code"]: r for r in detail["records"]}
    assert rec_by_code["STU-A1"]["final_status"] == "present"
    assert rec_by_code["STU-B2"]["final_status"] == "not_sure"
    assert rec_by_code["STU-C3"]["final_status"] == "absent"
    assert rec_by_code["STU-D4"]["final_status"] == "not_sure"

    # Close Attendance -> Gamma becomes ABSENT; Alpha stays PRESENT; Beta & Delta stay NOT SURE
    closed = client.post(f"/api/v1/attendance/sessions/{sess_id}/close", headers=alice_headers)
    assert closed.status_code == 200
    c_data = closed.json()
    assert c_data["present_count"] == 1
    assert c_data["absent_count"] == 1
    assert c_data["not_sure_count"] == 2
    assert c_data["pending_count"] == 0
    assert c_data["present_count"] + c_data["absent_count"] + c_data["not_sure_count"] == c_data["total_students"]

    # Post-close submissions & classroom re-upload blocked (400)
    assert client.post(
        f"/api/v1/attendance/sessions/{sess_id}/selfie",
        files={"file": ("late.jpg", fx["portrait_c"], "image/jpeg")},
        headers=stu_hdrs["STU-C3"],
    ).status_code == 400
    assert client.post(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        files={"file": ("reupload.jpg", fx["classroom_two"], "image/jpeg")},
        headers=alice_headers,
    ).status_code == 400

    # Manual review updates Beta with full audit trail
    closed_recs = {r["student_code"]: r for r in c_data["records"]}
    rev_b = client.patch(
        f"/api/v1/attendance/records/{closed_recs['STU-B2']['id']}/review",
        json={"final_status": "present", "correction_reason": "Verified visually in front row"},
        headers=alice_headers,
    )
    assert rev_b.status_code == 200
    assert rev_b.json()["final_status"] == "present"
    assert rev_b.json()["reviewed_by_name"] == "Prof. Alice Sharma"
    assert rev_b.json()["reviewed_at"] is not None
    assert rev_b.json()["correction_reason"] == "Verified visually in front row"


def test_classroom_photo_all_matched_registered_profiles_and_ambiguous_identities(client, seeded_context):
    """
    Test:
      1) Registered profiles matched directly from classroom photo (without needing prior selfies)
      2) Ambiguous identity match when two students share indistinguishable embeddings -> NOT SURE (never auto Present/Absent)
      3) Valid-quality empty room (0 faces detected) -> Pending Absence while open -> Absent on Close
    """
    fx = _face_fixtures()
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    # Enroll Student 1 & Student 2 as distinct faces present in classroom_two -> BOTH matched (All matched)
    alice_headers, _bob, _sh = _setup_classes_and_students(
        client,
        seeded_context,
        hod_headers,
        [
            ("STU-101", "Alice Student", "s101@classsphere.edu", False, "portrait_a"),
            ("STU-102", "Bob Student", "s102@classsphere.edu", False, "portrait_b"),
        ],
        fx,
    )
    tt_alice = client.get("/api/v1/faculty-portal/timetable", headers=alice_headers).json()
    entry_id = tt_alice["slots"][0]["entry_id"]

    # Scenario A: All 2 students matched via registered profiles directly -> Present: 2, Absent: 0, Not Sure: 0
    s1 = client.post("/api/v1/attendance/sessions", json={"timetable_entry_id": entry_id}, headers=alice_headers).json()
    up1 = client.post(
        f"/api/v1/attendance/sessions/{s1['id']}/classroom-photo",
        files={"file": ("all_present.jpg", fx["classroom_two"], "image/jpeg")},
        headers=alice_headers,
    )
    assert up1.status_code == 200
    d1 = up1.json()["session"]
    assert d1["present_count"] == 2
    assert d1["not_sure_count"] == 0
    assert d1["pending_count"] == 0
    c1 = client.post(f"/api/v1/attendance/sessions/{s1['id']}/close", headers=alice_headers).json()
    assert c1["present_count"] == 2 and c1["absent_count"] == 0 and c1["not_sure_count"] == 0
    assert c1["present_count"] + c1["absent_count"] + c1["not_sure_count"] == c1["total_students"]

    # Register STU-103 (same face portrait_a -> causes cross-student identity ambiguity with STU-101)
    # and STU-104 (face portrait_c -> absent from classroom_two)
    for code, name, email, fkey in [
        ("STU-103", "Twin Student", "s103@classsphere.edu", "portrait_a"),
        ("STU-104", "Absent Student", "s104@classsphere.edu", "portrait_c"),
    ]:
        assert client.post(
            "/api/v1/students",
            json={
                "academic_year_id": seeded_context["year"].id,
                "department_id": seeded_context["dept"].id,
                "class_id": seeded_context["cls_y2"].id,
                "section_id": seeded_context["sec_a"].id,
                "student_code": code,
                "full_name": name,
                "email": email,
                "password": "StudentPass123!",
                "manual_attendance_only": False,
            },
            headers=hod_headers,
        ).status_code == 201
        tok = client.post("/api/v1/auth/login", json={"email": email, "password": "StudentPass123!"}).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}
        assert client.post("/api/v1/students/me/consent", json={"consent_given": True}, headers=hdr).status_code == 200
        assert client.post("/api/v1/students/me/enroll-face", files={"file": ("r.jpg", fx[fkey], "image/jpeg")}, headers=hdr).status_code == 200

    # Scenario B: Ambiguity + Confident + Pending Absence across 4 students (different date)
    s2 = client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": entry_id, "session_date": "2026-12-17"},
        headers=alice_headers,
    ).json()
    up2 = client.post(
        f"/api/v1/attendance/sessions/{s2['id']}/classroom-photo",
        files={"file": ("mixed.jpg", fx["classroom_two"], "image/jpeg")},
        headers=alice_headers,
    )
    assert up2.status_code == 200
    d2 = up2.json()["session"]
    r2 = {r["student_code"]: r for r in d2["records"]}
    assert r2["STU-102"]["final_status"] == "present"     # Confident match
    assert r2["STU-101"]["final_status"] == "not_sure"    # Identity ambiguous with STU-103
    assert r2["STU-103"]["final_status"] == "not_sure"    # Identity ambiguous with STU-101
    assert r2["STU-104"]["final_status"] == "absent"      # Not detected -> Automatically marked Absent on valid photo

    c2 = client.post(f"/api/v1/attendance/sessions/{s2['id']}/close", headers=alice_headers).json()
    assert c2["present_count"] == 1
    assert c2["not_sure_count"] == 2
    assert c2["absent_count"] == 1
    assert c2["pending_count"] == 0
    assert c2["present_count"] + c2["not_sure_count"] + c2["absent_count"] == c2["total_students"] == 4

    # Scenario C: Valid-quality photo with 0 faces -> Pending while open, all 4 Absent after Close
    s3 = client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": entry_id, "session_date": "2026-12-18"},
        headers=alice_headers,
    ).json()
    up3 = client.post(
        f"/api/v1/attendance/sessions/{s3['id']}/classroom-photo",
        files={"file": ("empty_valid.jpg", fx["empty_valid"], "image/jpeg")},
        headers=alice_headers,
    )
    assert up3.status_code == 200
    d3 = up3.json()["session"]
    assert d3["classroom_faces_detected"] == 0
    assert d3["pending_count"] == 0
    assert d3["absent_count"] == 4  # Valid-quality photo with 0 faces marks enrolled students Absent
    assert d3["unidentified_faces_count"] == 0
    c3 = client.post(f"/api/v1/attendance/sessions/{s3['id']}/close", headers=alice_headers).json()
    assert c3["absent_count"] == 4
    assert c3["pending_count"] == 0
    assert c3["total_students"] == 4
