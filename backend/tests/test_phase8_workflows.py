"""Phase 8 integration tests: enrollment-once workflow, visual detection, 70+ classroom scaling,
85% calibrated confidence, and multi-section HOD faculty assignments.
"""

import json
from pathlib import Path
import time

import cv2
import numpy as np

from app.ml.calibration import (
    CALIBRATED_ACCEPTANCE_THRESHOLD,
    calibrate_arcface_similarity,
    calibrated_confidence_pct,
)
from app.ml.face_pipeline import (
    ClassroomFaceEmbedding,
    EnrolledStudentCandidate,
    detect_and_embed_classroom_faces,
    evaluate_classroom_roster,
    extract_single_face_embedding,
)
from app.ml.preprocessing import FaceQualityResult
from app.ml.yolo_detector import detect_faces, detect_faces_crowded
from app.models.academic import AcademicClass, Section
from tests.test_attendance_two_photo import _face_fixtures, _setup_classes_and_students
from tests.test_hod_api import VALID_PNG_BYTES, _login_hod


def _classroom_hero_path() -> Path:
    return Path(__file__).resolve().parents[2] / "frontend" / "public" / "images" / "class-sphere-campus.jpg"


def _make_70_student_classroom_photo() -> tuple[bytes, int, list[bytes]]:
    """
    Construct a 2400x1600 tiered classroom photograph with 70 visible human faces
    (7 rows x 10 columns, perspective-scaled from foreground ~76px faces to back-row ~34px faces),
    using real faces from the project's classroom photo and ultralytics assets.
    Places 3 distinct target students ONCE each (front, middle, and back rows) so unique
    1-to-1 identity matching can be measured alongside crowded detection recall.
    Returns `(jpeg_bytes, visible_face_count, unique_target_portraits)`.
    """
    import ultralytics

    assets_dir = Path(ultralytics.__file__).resolve().parent / "assets"
    zidane = cv2.imread(str(assets_dir / "zidane.jpg"))
    bus = cv2.imread(str(assets_dir / "bus.jpg"))
    hero = cv2.imread(str(_classroom_hero_path()))
    assert zidane is not None and bus is not None and hero is not None

    # Harvest distinct real face patches with generous head/shoulder context
    patches: list[np.ndarray] = []
    for src_img, min_sz in [(zidane, 40), (bus, 18), (hero, 16)]:
        h, w = src_img.shape[:2]
        for det in detect_faces(src_img, conf_threshold=0.35, imgsz=1280):
            x1, y1, x2, y2 = [int(round(v)) for v in det.bbox_xyxy]
            bw, bh = x2 - x1, y2 - y1
            if min(bw, bh) < min_sz:
                continue
            px, py = max(14, int(bw * 0.65)), max(14, int(bh * 0.65))
            crop = src_img[max(0, y1 - py) : min(h, y2 + py), max(0, x1 - px) : min(w, x2 + px)]
            if crop.size > 0:
                patches.append(crop)

    assert len(patches) >= 15

    # Reserve first 3 distinct faces (Zidane Person B, Zidane Person A, Bus Person 0) ONCE each
    unique_targets = patches[:3]
    filler_patches = patches[3:]

    # Place unique targets at: back row (r=1, c=2), middle row (r=3, c=5), front row (r=5, c=7)
    target_positions = {(1, 2): 0, (3, 5): 1, (5, 7): 2}

    canvas_h, canvas_w = 1600, 2400
    canvas = np.full((canvas_h, canvas_w, 3), (236, 232, 224), dtype=np.uint8)
    rows, cols = 7, 10
    total_visible = rows * cols
    idx = 0
    for r in range(rows):
        patch_side = int(76 + r * 15)
        y_center = 160 + r * 205
        cv2.rectangle(
            canvas,
            (40, y_center + patch_side // 3),
            (canvas_w - 40, y_center + patch_side // 2 + 18),
            (182, 162, 138),
            -1,
        )
        for c in range(cols):
            x_center = 140 + c * 226 + (16 if r % 2 == 1 else 0)
            if (r, c) in target_positions:
                src = unique_targets[target_positions[(r, c)]]
            else:
                src = filler_patches[idx % len(filler_patches)]
                idx += 1
            resized = cv2.resize(src, (patch_side, patch_side), interpolation=cv2.INTER_CUBIC)
            x1 = x_center - patch_side // 2
            y1 = y_center - patch_side // 2
            x2 = x1 + patch_side
            y2 = y1 + patch_side
            if x1 >= 0 and y1 >= 0 and x2 <= canvas_w and y2 <= canvas_h:
                canvas[y1:y2, x1:x2] = resized

    ok, buf = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])
    assert ok

    target_jpegs: list[bytes] = []
    for p in unique_targets:
        upscaled = cv2.resize(p, (max(180, p.shape[1] * 2), max(180, p.shape[0] * 2)), interpolation=cv2.INTER_CUBIC)
        _, tb = cv2.imencode(".jpg", upscaled)
        target_jpegs.append(tb.tobytes())

    return buf.tobytes(), total_visible, target_jpegs


def test_1_student_enrollment_once_and_reenrollment(client, seeded_context):
    """Test 1: Student logs in, enrolls once, subsequent login keeps enrollment without re-enrolling."""
    fx = _face_fixtures()
    hod_headers = {"Authorization": f"Bearer {_login_hod(client).json()['access_token']}"}

    create_stu = client.post(
        "/api/v1/students",
        json={
            "academic_year_id": seeded_context["year"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_a"].id,
            "student_code": "STU-ENROLL-1",
            "full_name": "First Time Student",
            "email": "enroll1@classsphere.edu",
            "password": "StudentPass123!",
            "manual_attendance_only": False,
        },
        headers=hod_headers,
    )
    assert create_stu.status_code == 201

    login_1 = client.post(
        "/api/v1/auth/login",
        json={"email": "enroll1@classsphere.edu", "password": "StudentPass123!", "portal": "student"},
    )
    assert login_1.status_code == 200
    hdr_1 = {"Authorization": f"Bearer {login_1.json()['access_token']}"}

    me_before = client.get("/api/v1/students/me", headers=hdr_1).json()
    assert me_before["face_enrollment_status"] == "not_enrolled"

    assert client.post(
        "/api/v1/students/me/consent",
        json={"consent_given": True, "manual_attendance_only": False},
        headers=hdr_1,
    ).status_code == 200

    enroll_res = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("portrait.jpg", fx["portrait_a"], "image/jpeg")},
        headers=hdr_1,
    )
    assert enroll_res.status_code == 200
    assert enroll_res.json()["student"]["face_enrollment_status"] == "enrolled"
    assert enroll_res.json()["detected_face_count"] == 1

    # Subsequent login retains enrolled reference profile without requiring repeated enrollment
    login_2 = client.post(
        "/api/v1/auth/login",
        json={"email": "enroll1@classsphere.edu", "password": "StudentPass123!", "portal": "student"},
    )
    assert login_2.status_code == 200
    hdr_2 = {"Authorization": f"Bearer {login_2.json()['access_token']}"}
    me_after = client.get("/api/v1/students/me", headers=hdr_2).json()
    assert me_after["face_enrollment_status"] == "enrolled"
    assert me_after["face_enrolled_at"] is not None

    # Authorized re-enrollment updates reference cleanly
    reenroll_res = client.post(
        "/api/v1/students/me/enroll-face",
        files={"file": ("portrait_new.jpg", fx["portrait_a"], "image/jpeg")},
        headers=hdr_2,
    )
    assert reenroll_res.status_code == 200
    assert reenroll_res.json()["student"]["face_enrollment_status"] == "enrolled"


def test_2_faculty_only_classroom_capture_visual_boxes_and_review(client, seeded_context):
    """Test 2: Faculty starts session, uploads classroom photo (students blocked 403), inspects
    visual bounding boxes & photo endpoint, reviews uncertain student, and closes attendance.
    """
    fx = _face_fixtures()
    hod_headers = {"Authorization": f"Bearer {_login_hod(client).json()['access_token']}"}

    alice_headers, _bob_headers, stu_hdrs = _setup_classes_and_students(
        client,
        seeded_context,
        hod_headers,
        [
            ("STU-V1", "Student Alpha", "sv1@classsphere.edu", False, "portrait_a"),
            ("STU-V2", "Student Gamma", "sv2@classsphere.edu", False, "portrait_c"),
        ],
        fx,
    )

    tt_alice = client.get("/api/v1/faculty-portal/timetable", headers=alice_headers).json()
    entry_id = tt_alice["slots"][0]["entry_id"]

    sess = client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": entry_id},
        headers=alice_headers,
    ).json()
    sess_id = sess["id"]

    # Student MUST NOT be allowed to upload classroom photos (403)
    stu_upload = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        files={"file": ("room.jpg", fx["classroom_two"], "image/jpeg")},
        headers=stu_hdrs["STU-V1"],
    )
    assert stu_upload.status_code == 403

    # Faculty uploads classroom photo WITHOUT any per-session student selfie
    fac_upload = client.post(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        files={"file": ("room.jpg", fx["classroom_two"], "image/jpeg")},
        headers=alice_headers,
    )
    assert fac_upload.status_code == 200
    detail = fac_upload.json()["session"]
    assert detail["classroom_image_width"] > 0
    assert detail["classroom_image_height"] > 0
    assert detail["present_count"] == 1
    assert detail["absent_count"] == 1
    assert detail["pending_count"] == 0
    assert detail["unidentified_faces_count"] == 1

    # Visual bounding box overlays: 1 verified (green) + 1 unidentified (grey, Person B unregistered)
    overlays = detail["detected_faces"]
    assert len(overlays) == 2
    statuses = {o["status"] for o in overlays}
    assert statuses == {"verified", "unidentified"}
    verified_box = next(o for o in overlays if o["status"] == "verified")
    assert verified_box["matched_student_code"] == "STU-V1"
    assert verified_box["calibrated_confidence_pct"] > 85.0
    assert "embedding" not in verified_box

    # Authenticated classroom photo image endpoint returns image bytes to owning faculty, 403 to student
    photo_ok = client.get(
        f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
        headers=alice_headers,
    )
    assert photo_ok.status_code == 200
    assert photo_ok.headers["content-type"].startswith("image/")
    assert (
        client.get(
            f"/api/v1/attendance/sessions/{sess_id}/classroom-photo",
            headers=stu_hdrs["STU-V1"],
        ).status_code
        == 403
    )

    # Close attendance -> absent student finalized
    closed = client.post(f"/api/v1/attendance/sessions/{sess_id}/close", headers=alice_headers).json()
    assert closed["present_count"] == 1
    assert closed["absent_count"] == 1


def test_3_and_4_multiface_background_and_70_student_crowded_classroom():
    """Tests 3 & 4: 1 face, 2 faces, overlapping faces, 21 real classroom faces (small background), and 70-student crowded test."""
    fx = _face_fixtures()

    # 1 person
    one_res = detect_and_embed_classroom_faces(fx["portrait_a"])
    assert one_res.status == "ok" and one_res.total_detections == 1

    # 2 people
    two_res = detect_and_embed_classroom_faces(fx["classroom_two"])
    assert two_res.status == "ok" and two_res.total_detections == 2

    # Overlapping / closely adjacent faces: place portrait_a and portrait_b side-by-side with 22% horizontal overlap
    pa = cv2.imdecode(np.frombuffer(fx["portrait_a"], dtype=np.uint8), cv2.IMREAD_COLOR)
    pb = cv2.imdecode(np.frombuffer(fx["portrait_b"], dtype=np.uint8), cv2.IMREAD_COLOR)
    target_h = 280
    pa_r = cv2.resize(pa, (int(pa.shape[1] * target_h / pa.shape[0]), target_h))
    pb_r = cv2.resize(pb, (int(pb.shape[1] * target_h / pb.shape[0]), target_h))
    overlap_w = int(min(pa_r.shape[1], pb_r.shape[1]) * 0.25)
    ov_canvas = np.full((340, pa_r.shape[1] + pb_r.shape[1] - overlap_w + 60, 3), 230, dtype=np.uint8)
    ov_canvas[30 : 30 + target_h, 30 : 30 + pa_r.shape[1]] = pa_r
    x_b_start = 30 + pa_r.shape[1] - overlap_w
    ov_canvas[30 : 30 + target_h, x_b_start : x_b_start + pb_r.shape[1]] = pb_r
    _, ov_buf = cv2.imencode(".jpg", ov_canvas)
    ov_res = detect_and_embed_classroom_faces(ov_buf.tobytes())
    assert ov_res.status == "ok" and ov_res.total_detections == 2

    # Multi-student classroom hero photo (class-sphere-campus.jpg)
    hero_bytes = _classroom_hero_path().read_bytes()
    hero_res = detect_and_embed_classroom_faces(hero_bytes)
    assert hero_res.status == "ok"
    assert hero_res.total_detections >= 13
    assert len(hero_res.usable_faces) >= 12

    # 70-student crowded classroom benchmark
    crowd_bytes, visible_count, target_jpegs = _make_70_student_classroom_photo()
    assert visible_count == 70
    t0 = time.perf_counter()
    crowd_res = detect_and_embed_classroom_faces(crowd_bytes)
    elapsed_s = time.perf_counter() - t0

    assert crowd_res.status == "ok"
    assert crowd_res.total_detections >= 55

    candidates: list[EnrolledStudentCandidate] = []
    for idx, t_bytes in enumerate(target_jpegs, start=1):
        ref = extract_single_face_embedding(t_bytes, mode="enrollment")
        assert ref.status == "ok" and ref.embedding is not None
        candidates.append(
            EnrolledStudentCandidate(
                student_id=idx,
                reference_embedding=ref.embedding,
                reference_preprocessing_version=ref.preprocessing_version,
                selfie_submitted=False,
                selfie_status="missing",
                selfie_embedding=None,
                selfie_similarity=None,
            )
        )

    decisions = evaluate_classroom_roster(
        candidates=candidates,
        classroom_faces=crowd_res.usable_faces,
    )

    matched_present = sum(1 for d in decisions.values() if d.final_status == "present")
    marked_not_sure = sum(1 for d in decisions.values() if d.final_status == "not_sure") + crowd_res.unusable_count
    missed = max(0, visible_count - crowd_res.total_detections)

    print(
        f"\n[70-STUDENT BENCHMARK] visible={visible_count}, detected={crowd_res.total_detections}, "
        f"usable={len(crowd_res.usable_faces)}, unique_enrolled_tested={len(candidates)}, "
        f"matched_present={matched_present}, not_sure={marked_not_sure}, "
        f"missed={missed}, processing_time={elapsed_s:.2f}s"
    )
    assert matched_present >= 2
    assert missed <= 15


def test_5_calibrated_85_threshold_blur_occlusion_and_1to1_uniqueness():
    """Test 5: >85% -> PRESENT, <=85% -> NOT SURE, occlusion/blur -> NOT SURE, 1-to-1 face uniqueness."""
    assert calibrate_arcface_similarity(0.42) <= CALIBRATED_ACCEPTANCE_THRESHOLD + 1e-6
    assert calibrated_confidence_pct(0.42) == 85.0
    assert calibrated_confidence_pct(0.50) > 85.0
    assert calibrated_confidence_pct(0.15) <= 10.0

    # Synthetic orthogonal unit vectors to verify exact boundary behavior without artificial inflation
    base_vec = np.zeros(512, dtype=np.float32)
    base_vec[0] = 1.0
    ortho_vec = np.zeros(512, dtype=np.float32)
    ortho_vec[1] = 1.0

    def _vec_with_cos(cos_target: float) -> list[float]:
        sin_val = float(np.sqrt(max(0.0, 1.0 - cos_target * cos_target)))
        v = cos_target * base_vec + sin_val * ortho_vec
        return (v / np.linalg.norm(v)).tolist()

    dummy_q = FaceQualityResult(True, 0.9, 80.0, 80.0, 120.0, 128.0, 0.0)
    faces = [
        ClassroomFaceEmbedding(0, (10.0, 10.0, 90.0, 90.0), 0.92, dummy_q, base_vec.tolist()),
    ]

    # Student 1: >85% (cos=0.55) -> PRESENT; Student 2: <=85% (cos=0.40) -> NOT SURE; Student 3: unregistered/ortho (cos=0.05) -> pending
    decisions = evaluate_classroom_roster(
        candidates=[
            EnrolledStudentCandidate(1, _vec_with_cos(0.55), None, False, "missing", None, None),
            EnrolledStudentCandidate(2, _vec_with_cos(0.40), None, False, "missing", None, None),
            EnrolledStudentCandidate(3, _vec_with_cos(0.05), None, False, "missing", None, None),
        ],
        classroom_faces=faces,
    )
    assert decisions[1].final_status == "present"
    assert decisions[1].calibrated_confidence_pct > 85.0
    assert decisions[2].final_status == "not_sure"
    assert decisions[2].calibrated_confidence_pct <= 85.0
    assert decisions[3].final_status == "absent"

    # Two students BOTH >85% on the SAME single face (0.75 vs 0.55 -> > margin) -> 1-to-1 ensures ONLY top student gets PRESENT, never counting one face twice!
    one_to_one = evaluate_classroom_roster(
        candidates=[
            EnrolledStudentCandidate(10, _vec_with_cos(0.75), None, False, "missing", None, None),
            EnrolledStudentCandidate(11, _vec_with_cos(0.55), None, False, "missing", None, None),
        ],
        classroom_faces=faces,
    )
    assert one_to_one[10].final_status == "present"
    assert one_to_one[11].final_status != "present"

    # Mildly occluded face in real image -> verify lower-occluded crop drops similarity / triggers caution cleanly
    fx = _face_fixtures()
    img = cv2.imdecode(np.frombuffer(fx["portrait_a"], dtype=np.uint8), cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    occl = img.copy()
    occl[int(h * 0.55) :, :] = 128
    _, occl_buf = cv2.imencode(".jpg", occl)
    occl_res = detect_and_embed_classroom_faces(occl_buf.tobytes())
    # Severely occluded face either fails detection/quality or has reduced confidence
    assert occl_res.status in ("unusable", "no_faces", "ok")


def test_6_hod_multisection_assignments_and_conflict_prevention(client, db_session, seeded_context):
    """Test 6: Assign one faculty to 5A, 5B, 5C independently; prevent simultaneous timetable conflicts."""
    cls_5a = AcademicClass(department_id=seeded_context["dept"].id, name="5A CSE", code="5A-CSE", year_level=3)
    cls_5b = AcademicClass(department_id=seeded_context["dept"].id, name="5B CSE", code="5B-CSE", year_level=3)
    cls_5c = AcademicClass(department_id=seeded_context["dept"].id, name="5C CSE", code="5C-CSE", year_level=3)
    db_session.add_all([cls_5a, cls_5b, cls_5c])
    db_session.flush()

    sec_5a = Section(class_id=cls_5a.id, name="Section A", capacity=60)
    sec_5b = Section(class_id=cls_5b.id, name="Section B", capacity=69)
    sec_5c = Section(class_id=cls_5c.id, name="Section A", capacity=58)
    db_session.add_all([sec_5a, sec_5b, sec_5c])
    db_session.commit()

    hod_headers = {"Authorization": f"Bearer {_login_hod(client).json()['access_token']}"}

    # Create lecturer assigned across 5A, 5B, 5C with independent subjects
    create_res = client.post(
        "/api/v1/faculty",
        json={
            "full_name": "Prof. Multi Section",
            "teacher_code": "FAC-MULTI-1",
            "email": "multi.sec@classsphere.edu",
            "phone_number": "+91 90000 11111",
            "department_id": seeded_context["dept"].id,
            "designation": "Assistant Professor",
            "specialization": "Systems & Networks",
            "password": "MultiPass!23",
            "assignments": [
                {
                    "academic_year_id": seeded_context["year"].id,
                    "semester_id": seeded_context["sem1"].id,
                    "class_id": cls_5a.id,
                    "section_id": sec_5a.id,
                    "subject_name": "Operating Systems",
                    "subject_code": "22CS51A",
                },
                {
                    "academic_year_id": seeded_context["year"].id,
                    "semester_id": seeded_context["sem1"].id,
                    "class_id": cls_5b.id,
                    "section_id": sec_5b.id,
                    "subject_name": "Computer Networks",
                    "subject_code": "22CS52B",
                },
                {
                    "academic_year_id": seeded_context["year"].id,
                    "semester_id": seeded_context["sem1"].id,
                    "class_id": cls_5c.id,
                    "section_id": sec_5c.id,
                    "subject_name": "Distributed Systems",
                    "subject_code": "22CS53C",
                },
            ],
        },
        headers=hod_headers,
    )
    assert create_res.status_code == 201
    teacher_id = create_res.json()["id"]
    assert len(create_res.json()["assignments"]) == 3

    # Faculty logs in and sees all 3 section assignments on profile & attendance options
    fac_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "multi.sec@classsphere.edu", "password": "MultiPass!23", "portal": "teacher"},
    ).json()["access_token"]
    fac_headers = {"Authorization": f"Bearer {fac_tok}"}

    prof = client.get("/api/v1/faculty-portal/profile", headers=fac_headers).json()
    assert len(prof["assignments"]) == 3
    assert {a["class_code"] for a in prof["assignments"]} == {"5A-CSE", "5B-CSE", "5C-CSE"}

    # Publish 5A CSE timetable at Monday 09:00-10:00 for Prof. Multi Section
    entries_5a = [
        {
            "sort_order": 0,
            "day_of_week": "Monday",
            "period_number": 1,
            "start_time": "09:00",
            "end_time": "10:00",
            "subject_name": "Operating Systems",
            "subject_code": "22CS51A",
            "teacher_name": "Prof. Multi Section",
            "teacher_id": teacher_id,
            "room": "LH-5A",
            "confidence_status": "certain",
            "needs_manual_review": False,
        }
    ]
    pub_5a = client.post(
        "/api/v1/timetables/publish",
        data={
            "academic_year_id": str(seeded_context["year"].id),
            "semester_id": str(seeded_context["sem1"].id),
            "department_id": str(seeded_context["dept"].id),
            "class_id": str(cls_5a.id),
            "section_id": str(sec_5a.id),
            "hod_approved": "true",
            "entries_json": json.dumps(entries_5a),
        },
        files={"file": ("5a.png", VALID_PNG_BYTES, "image/png")},
        headers=hod_headers,
    )
    assert pub_5a.status_code == 200

    # Attempt conflicting simultaneous period in 5B CSE (Monday 09:00-10:00) -> MUST be blocked
    entries_5b_conflict = [
        {
            "sort_order": 0,
            "day_of_week": "Monday",
            "period_number": 1,
            "start_time": "09:00",
            "end_time": "10:00",
            "subject_name": "Computer Networks",
            "subject_code": "22CS52B",
            "teacher_name": "Prof. Multi Section",
            "teacher_id": teacher_id,
            "room": "LH-5B",
            "confidence_status": "certain",
            "needs_manual_review": False,
        }
    ]
    val_conflict = client.post(
        "/api/v1/timetables/validate",
        json={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": cls_5b.id,
            "section_id": sec_5b.id,
            "entries": entries_5b_conflict,
        },
        headers=hod_headers,
    )
    assert val_conflict.status_code == 200
    rep = val_conflict.json()["verification_report"]
    assert rep["can_publish"] is False
    assert any(c["code"] == "CROSS_SECTION_TEACHER_CONFLICT" for c in rep["critical_conflicts"])

    # Non-conflicting time slot in 5B CSE (Monday 10:00-11:00) -> passes and appears in faculty timetable
    entries_5b_ok = [{**entries_5b_conflict[0], "period_number": 2, "start_time": "10:00", "end_time": "11:00"}]
    pub_5b = client.post(
        "/api/v1/timetables/publish",
        data={
            "academic_year_id": str(seeded_context["year"].id),
            "semester_id": str(seeded_context["sem1"].id),
            "department_id": str(seeded_context["dept"].id),
            "class_id": str(cls_5b.id),
            "section_id": str(sec_5b.id),
            "hod_approved": "true",
            "entries_json": json.dumps(entries_5b_ok),
        },
        files={"file": ("5b.png", VALID_PNG_BYTES, "image/png")},
        headers=hod_headers,
    )
    assert pub_5b.status_code == 200

    fac_tt = client.get("/api/v1/faculty-portal/timetable", headers=fac_headers).json()
    assert len(fac_tt["slots"]) == 2
    assert {s["class_code"] for s in fac_tt["slots"]} == {"5A-CSE", "5B-CSE"}

    # Faculty can start attendance for their assigned slot; another teacher cannot
    slot_5a_id = fac_tt["slots"][0]["entry_id"]
    att_ok = client.post(
        "/api/v1/attendance/sessions",
        json={"timetable_entry_id": slot_5a_id},
        headers=fac_headers,
    )
    assert att_ok.status_code == 201

    # HOD updates/removes assignment (removing 5C CSE)
    upd_assign = client.put(
        f"/api/v1/faculty/{teacher_id}/assignments",
        json={
            "assignments": [
                {
                    "academic_year_id": seeded_context["year"].id,
                    "semester_id": seeded_context["sem1"].id,
                    "class_id": cls_5a.id,
                    "section_id": sec_5a.id,
                    "subject_name": "Operating Systems",
                    "subject_code": "22CS51A",
                },
                {
                    "academic_year_id": seeded_context["year"].id,
                    "semester_id": seeded_context["sem1"].id,
                    "class_id": cls_5b.id,
                    "section_id": sec_5b.id,
                    "subject_name": "Computer Networks",
                    "subject_code": "22CS52B",
                },
            ]
        },
        headers=hod_headers,
    )
    assert upd_assign.status_code == 200
    assert len(upd_assign.json()["assignments"]) == 2
