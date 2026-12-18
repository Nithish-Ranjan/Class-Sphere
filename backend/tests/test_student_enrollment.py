"""Step B integration tests: student creation, role permissions, consent, and YOLO+ArcFace enrollment."""

from pathlib import Path

import cv2
from sqlalchemy import select

from app.ml.yolo_detector import detect_faces
from app.models.student import StudentProfile
from tests.test_hod_api import VALID_PNG_BYTES, _login_hod


def _portrait_crop_bytes() -> tuple[bytes, bytes, bytes]:
    """Return (single_portrait_jpg, multi_face_jpg, blurred_portrait_jpg) from zidane.jpg."""
    import ultralytics

    zidane_path = Path(ultralytics.__file__).resolve().parent / "assets" / "zidane.jpg"
    zidane_bytes = zidane_path.read_bytes()
    img = cv2.imdecode(
        __import__("numpy").frombuffer(zidane_bytes, dtype="uint8"),
        cv2.IMREAD_COLOR,
    )
    dets = detect_faces(img, conf_threshold=0.40)
    assert len(dets) == 2
    x1, y1, x2, y2 = [int(round(v)) for v in dets[0].bbox_xyxy]
    h, w = img.shape[:2]
    pad_x = max(40, x2 - x1)
    pad_y = max(40, y2 - y1)
    portrait = img[max(0, y1 - pad_y) : min(h, y2 + pad_y), max(0, x1 - pad_x) : min(w, x2 + pad_x)]
    _, ok_buf = cv2.imencode(".jpg", portrait)
    blurred = cv2.GaussianBlur(portrait, (35, 35), 15)
    _, blur_buf = cv2.imencode(".jpg", blurred)
    return ok_buf.tobytes(), zidane_bytes, blur_buf.tobytes()


def test_student_registration_consent_and_face_enrollment_lifecycle(client, seeded_context, db_session):
    hod_token = _login_hod(client).json()["access_token"]
    hod_headers = {"Authorization": f"Bearer {hod_token}"}

    # 1. HOD creates a student linked to seeded CSE Y2 Section A
    student_payload = {
        "student_code": "STU-CSE-001",
        "full_name": "Aarav Deshpande",
        "email": "aarav.student@classsphere.edu",
        "password": "StudentPass123!",
        "academic_year_id": seeded_context["year"].id,
        "department_id": seeded_context["dept"].id,
        "class_id": seeded_context["cls_y2"].id,
        "section_id": seeded_context["sec_a"].id,
        "batch": "B1",
    }
    created = client.post("/api/v1/students", json=student_payload, headers=hod_headers)
    assert created.status_code == 201
    stu_json = created.json()
    assert stu_json["student_code"] == "STU-CSE-001"
    assert stu_json["face_enrollment_status"] == "not_enrolled"
    assert stu_json["biometric_consent"] is False
    assert "reference_embedding" not in stu_json
    assert "reference_image_path" not in stu_json

    # Duplicate student_code / email rejected with 409
    dup = client.post("/api/v1/students", json=student_payload, headers=hod_headers)
    assert dup.status_code == 409

    # 2. Student signs in; cannot access HOD routes or enroll before consent
    s_login = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav.student@classsphere.edu", "password": "StudentPass123!"},
    )
    assert s_login.status_code == 200
    assert s_login.json()["user"]["role"] == "student"
    s_headers = {"Authorization": f"Bearer {s_login.json()['access_token']}"}

    assert client.get("/api/v1/dashboard/overview", headers=s_headers).status_code == 403
    assert client.post("/api/v1/students", json=student_payload, headers=s_headers).status_code == 403

    me = client.get("/api/v1/students/me", headers=s_headers)
    assert me.status_code == 200
    assert "reference_embedding" not in me.json()

    portrait_ok, multi_face_jpg, blurred_jpg = _portrait_crop_bytes()

    # Enrollment before consent rejected cleanly
    no_consent = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("face.jpg", portrait_ok, "image/jpeg")},
        headers=s_headers,
    )
    assert no_consent.status_code == 400

    # 3. Grant biometric consent
    consent_res = client.post(
        "/api/v1/students/me/consent",
        json={"consent_given": True, "manual_attendance_only": False},
        headers=s_headers,
    )
    assert consent_res.status_code == 200
    assert consent_res.json()["biometric_consent"] is True
    assert consent_res.json()["consent_granted_at"] is not None

    # 4. Reject invalid/no-face/multi-face/blurry images while allowing retries
    no_face = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("blank.png", VALID_PNG_BYTES, "image/png")},
        headers=s_headers,
    )
    assert no_face.status_code == 422

    multi_face = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("group.jpg", multi_face_jpg, "image/jpeg")},
        headers=s_headers,
    )
    assert multi_face.status_code == 422
    assert "2 faces" in multi_face.json()["detail"]

    blurry = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("blur.jpg", blurred_jpg, "image/jpeg")},
        headers=s_headers,
    )
    assert blurry.status_code == 422

    # 5. Valid single face succeeds -> stores 512-D embedding in PostgreSQL cleanly
    ok_enroll = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("portrait.jpg", portrait_ok, "image/jpeg")},
        headers=s_headers,
    )
    assert ok_enroll.status_code == 200
    ok_data = ok_enroll.json()
    assert ok_data["student"]["face_enrollment_status"] == "enrolled"
    assert ok_data["student"]["preprocessing_version"] == "yolo_bbox_square_pad_v1"
    assert ok_data["detected_face_count"] == 1
    assert "reference_embedding" not in ok_data["student"]

    db_session.expire_all()
    db_stu = db_session.execute(
        select(StudentProfile).where(StudentProfile.student_code == "STU-CSE-001")
    ).scalar_one()
    assert db_stu.reference_embedding is not None and len(db_stu.reference_embedding) == 512
    stored_file = Path(db_stu.reference_image_path)
    assert stored_file.exists()

    # 6. Withdraw consent -> deletes embedding + reference image file + switches to manual alternative
    withdraw = client.post(
        "/api/v1/students/me/consent",
        json={"consent_given": False},
        headers=s_headers,
    )
    assert withdraw.status_code == 200
    w_json = withdraw.json()
    assert w_json["biometric_consent"] is False
    assert w_json["face_enrollment_status"] == "withdrawn"
    assert w_json["manual_attendance_only"] is True

    db_session.expire_all()
    db_stu_after = db_session.execute(
        select(StudentProfile).where(StudentProfile.student_code == "STU-CSE-001")
    ).scalar_one()
    assert db_stu_after.reference_embedding is None
    assert db_stu_after.reference_image_path is None
    assert not stored_file.exists()
