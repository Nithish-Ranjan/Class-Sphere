"""Functional, security, validation, and integration tests for Class Sphere HOD backend."""

import json
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, status
from sqlalchemy import select

from app.core.config import get_settings
from app.models.timetable import (
    ActivityLog,
    Timetable,
    TimetableEntry,
    TimetableRecipient,
    TimetableVersion,
)

# Minimal valid file payloads matching magic byte checks
VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def _login_hod(
    client,
    email: str = "hod.test@classsphere.edu",
    password: str = "SecurePass123!",
    portal: str | None = None,
):
    payload = {"email": email, "password": password}
    if portal is not None:
        payload["portal"] = portal
    return client.post("/api/v1/auth/login", json=payload)


def _valid_entries_for_sec_a():
    return [
        {
            "sort_order": 0,
            "day_of_week": "Monday",
            "period_number": 1,
            "start_time": "09:00",
            "end_time": "10:00",
            "subject_name": "Algorithms",
            "subject_code": "CS201",
            "teacher_name": "Prof. Alice Sharma",
            "room": "Room 101",
            "confidence_status": "certain",
            "needs_manual_review": False,
        },
        {
            "sort_order": 1,
            "day_of_week": "Monday",
            "period_number": 2,
            "start_time": "10:00",
            "end_time": "11:00",
            "subject_name": "DBMS",
            "subject_code": "CS203",
            "teacher_name": "Dr. Bob Nair",
            "room": "Room 102",
            "confidence_status": "certain",
            "needs_manual_review": False,
        },
    ]


def test_health_endpoint(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    assert resp.json() == {
        "status": "healthy",
        "database": "connected",
        "service": "class-sphere-api",
    }


def test_authentication_argon2id_and_role_enforcement(client, seeded_context):
    assert seeded_context["hod"].password_hash.startswith("$argon2id$")

    assert client.get("/api/v1/dashboard/overview").status_code == 401
    assert client.get("/api/v1/faculty").status_code == 401
    assert client.get("/api/v1/academic/structure").status_code == 401

    assert _login_hod(client, password="WrongPassword!").status_code == 401
    assert _login_hod(client, email="teacher.test@classsphere.edu", portal="hod").status_code == 403

    teacher_login = _login_hod(client, email="teacher.test@classsphere.edu")
    assert teacher_login.status_code == 200
    t_headers = {"Authorization": f"Bearer {teacher_login.json()['access_token']}"}
    assert client.get("/api/v1/dashboard/overview", headers=t_headers).status_code == 403
    assert client.get("/api/v1/faculty", headers=t_headers).status_code == 403
    assert client.get("/api/v1/students", headers=t_headers).status_code == 403

    ok = _login_hod(client)
    assert ok.status_code == 200
    body = ok.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "hod"
    token = body["access_token"]

    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "hod.test@classsphere.edu"

    out = client.post("/api/v1/auth/logout", headers=headers)
    assert out.status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_dashboard_faculty_and_academic_structure(client, seeded_context):
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    dash = client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash.status_code == 200
    dash_data = dash.json()
    assert dash_data["total_teachers"] == 3
    assert dash_data["total_classes"] == 1
    assert dash_data["total_sections"] == 3
    assert dash_data["timetable_status"]["published_timetables"] == 0

    fac = client.get("/api/v1/faculty", headers=headers)
    assert fac.status_code == 200
    assert fac.json()["total"] == 3

    fac_search = client.get("/api/v1/faculty", params={"search": "Alice"}, headers=headers)
    assert fac_search.status_code == 200
    assert fac_search.json()["total"] == 1
    assert fac_search.json()["items"][0]["teacher_code"] == "FAC-001"

    struct = client.get("/api/v1/academic/structure", headers=headers)
    assert struct.status_code == 200
    assert len(struct.json()["academic_years"]) == 1
    assert len(struct.json()["classes"]) == 1
    assert len(struct.json()["sections"]) == 3


def test_recipient_detection_deduplication_and_empty_section(client, seeded_context):
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res_a = client.get(
        "/api/v1/timetables/recipients",
        params={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_a"].id,
        },
        headers=headers,
    )
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert data_a["recipient_count"] == 2
    codes = {r["teacher_code"]: r["subjects"] for r in data_a["recipients"]}
    assert set(codes.keys()) == {"FAC-001", "FAC-002"}
    assert len(codes["FAC-001"]) == 2

    res_empty = client.get(
        "/api/v1/timetables/recipients",
        params={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_empty"].id,
        },
        headers=headers,
    )
    assert res_empty.status_code == 200
    assert res_empty.json()["recipient_count"] == 0


def test_deterministic_validator_all_10_rules_and_cross_section_conflicts(client, seeded_context):
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # First publish Section B with Prof. Carol Iyer in Room 202 on Monday 09:00-10:00
    sec_b_form = {
        "academic_year_id": str(seeded_context["year"].id),
        "semester_id": str(seeded_context["sem1"].id),
        "department_id": str(seeded_context["dept"].id),
        "class_id": str(seeded_context["cls_y2"].id),
        "section_id": str(seeded_context["sec_b"].id),
        "hod_approved": "true",
        "entries_json": json.dumps(
            [
                {
                    "sort_order": 0,
                    "day_of_week": "Monday",
                    "period_number": 1,
                    "start_time": "09:00",
                    "end_time": "10:00",
                    "subject_name": "Computer Networks",
                    "teacher_name": "Prof. Carol Iyer",
                    "room": "Room 202",
                    "confidence_status": "certain",
                    "needs_manual_review": False,
                }
            ]
        ),
    }
    pub_b = client.post(
        "/api/v1/timetables/publish",
        data=sec_b_form,
        files={"file": ("sec_b.png", VALID_PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert pub_b.status_code == 200, pub_b.text

    # Now validate problematic entries for Section A checking all deterministic rules
    bad_payload = {
        "academic_year_id": seeded_context["year"].id,
        "semester_id": seeded_context["sem1"].id,
        "department_id": seeded_context["dept"].id,
        "class_id": seeded_context["cls_y2"].id,
        "section_id": seeded_context["sec_a"].id,
        "entries": [
            # Row 0: Cross-section room conflict (Room 202) + unassigned teacher (Carol Iyer)
            {
                "sort_order": 0,
                "day_of_week": "Monday",
                "period_number": 1,
                "start_time": "09:00",
                "end_time": "10:00",
                "subject_name": "Algorithms",
                "teacher_name": "Prof. Carol Iyer",
                "room": "Room 202",
                "confidence_status": "certain",
                "needs_manual_review": False,
            },
            # Row 1: Overlapping period with Row 0 + intra room conflict + missing subject & teacher
            {
                "sort_order": 1,
                "day_of_week": "Monday",
                "period_number": 1,
                "start_time": "09:30",
                "end_time": "10:30",
                "subject_name": "",
                "teacher_name": "",
                "room": "Room 202",
                "confidence_status": "uncertain",
                "needs_manual_review": True,
                "review_reason": "Blurred cell",
            },
            # Row 2: Invalid start/end time (11:00 -> 10:00)
            {
                "sort_order": 2,
                "day_of_week": "Tuesday",
                "period_number": 2,
                "start_time": "11:00",
                "end_time": "10:00",
                "subject_name": "DBMS",
                "teacher_name": "Dr. Bob Nair",
                "room": "Room 102",
                "confidence_status": "certain",
                "needs_manual_review": False,
            },
            # Row 3 & 4: Duplicate entries + intra teacher overlap
            {
                "sort_order": 3,
                "day_of_week": "Wednesday",
                "period_number": 3,
                "start_time": "11:00",
                "end_time": "12:00",
                "subject_name": "Algorithms",
                "teacher_name": "Prof. Alice Sharma",
                "room": "Room 101",
                "confidence_status": "certain",
                "needs_manual_review": False,
            },
            {
                "sort_order": 4,
                "day_of_week": "Wednesday",
                "period_number": 3,
                "start_time": "11:00",
                "end_time": "12:00",
                "subject_name": "Algorithms",
                "teacher_name": "Prof. Alice Sharma",
                "room": "Room 101",
                "confidence_status": "certain",
                "needs_manual_review": False,
            },
        ],
    }

    val_res = client.post("/api/v1/timetables/validate", json=bad_payload, headers=headers)
    assert val_res.status_code == 200
    report = val_res.json()["verification_report"]
    assert report["verification_status"] == "blocked"
    assert report["can_publish"] is False
    codes = {issue["code"] for issue in report["critical_conflicts"]}
    warning_codes = {issue["code"] for issue in report["warnings"]}
    assert "CROSS_SECTION_ROOM_CONFLICT" in codes
    assert "TEACHER_NOT_ASSIGNED_TO_CLASS" in warning_codes
    assert "CLASS_PERIOD_OVERLAP" in codes
    assert "ROOM_OVERLAP" in codes
    assert "MISSING_SUBJECT" in codes
    assert "MISSING_TEACHER" in codes
    assert "START_AFTER_END" in codes
    assert "DUPLICATE_ENTRY" in codes

    # Attempting to publish blocked timetable is strictly rejected (422)
    blocked_pub = client.post(
        "/api/v1/timetables/publish",
        data={
            "academic_year_id": str(seeded_context["year"].id),
            "semester_id": str(seeded_context["sem1"].id),
            "department_id": str(seeded_context["dept"].id),
            "class_id": str(seeded_context["cls_y2"].id),
            "section_id": str(seeded_context["sec_a"].id),
            "hod_approved": "true",
            "entries_json": json.dumps(bad_payload["entries"]),
        },
        files={"file": ("blocked.png", VALID_PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert blocked_pub.status_code == 422

    # Missing room or unresolved manual review -> needs_correction (cannot publish!)
    needs_fix_entries = _valid_entries_for_sec_a()
    needs_fix_entries[0]["room"] = ""
    needs_fix_entries[0]["needs_manual_review"] = True
    needs_fix_res = client.post(
        "/api/v1/timetables/validate",
        json={**bad_payload, "entries": needs_fix_entries},
        headers=headers,
    )
    assert needs_fix_res.status_code == 200
    nf_report = needs_fix_res.json()["verification_report"]
    assert nf_report["verification_status"] == "needs_correction"
    assert nf_report["can_publish"] is False


def test_gemini_extraction_endpoint_and_error_resilience(client, seeded_context):
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    extract_form = {
        "academic_year_id": str(seeded_context["year"].id),
        "semester_id": str(seeded_context["sem1"].id),
        "department_id": str(seeded_context["dept"].id),
        "class_id": str(seeded_context["cls_y2"].id),
        "section_id": str(seeded_context["sec_a"].id),
    }

    # Simulated Gemini service outage returns graceful 503 without crashing app
    from app.services.gemini_timetable_service import GeminiExtractionError

    with patch(
        "app.services.timetable_service.extract_timetable_with_gemini",
        side_effect=GeminiExtractionError(
            category="service_unavailable",
            message="Unable to reach the Gemini AI service. Check internet connectivity.",
            status_code=503,
        ),
    ):
        outage = client.post(
            "/api/v1/timetables/extract",
            data=extract_form,
            files={"file": ("tt.png", VALID_PNG_BYTES, "image/png")},
            headers=headers,
        )
        assert outage.status_code == 503
        assert "Gemini AI" in outage.json()["detail"]

    # Simulated successful Gemini extraction with one uncertain cell -> needs_correction
    from app.schemas.timetable import ExtractionMetadataOut, TimetableEntryInput

    mock_meta = ExtractionMetadataOut(
        model="gemini-4-hydrogen",
        detected_title="CSE Year 2 Section A",
        unreadable_regions=["Monday Period 2 room slightly blurred"],
    )
    mock_entries = [
        TimetableEntryInput(
            sort_order=0,
            day_of_week="Monday",
            period_number=1,
            start_time="09:00",
            end_time="10:00",
            subject_name="Algorithms",
            teacher_name="Prof. Alice Sharma",
            room="Room 101",
            confidence_status="certain",
            needs_manual_review=False,
        ),
        TimetableEntryInput(
            sort_order=1,
            day_of_week="Monday",
            period_number=2,
            start_time="10:00",
            end_time="11:00",
            subject_name="DBMS",
            teacher_name="Dr. Bob Nair",
            room=None,
            confidence_status="uncertain",
            needs_manual_review=True,
            review_reason="Room number smudged",
        ),
    ]
    with patch(
        "app.services.timetable_service.extract_timetable_with_gemini",
        return_value=(mock_meta, mock_entries),
    ):
        ext_ok = client.post(
            "/api/v1/timetables/extract",
            data=extract_form,
            files={"file": ("tt.png", VALID_PNG_BYTES, "image/png")},
            headers=headers,
        )
        assert ext_ok.status_code == 200
        ext_data = ext_ok.json()
        assert ext_data["verification_report"]["total_entries"] == 2
        assert ext_data["verification_report"]["entries_requiring_review"] == 1
        assert ext_data["verification_report"]["verification_status"] == "needs_correction"


def test_timetable_upload_validation_versioning_and_file_access(client, db_session, seeded_context):
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    valid_entries = _valid_entries_for_sec_a()
    base_form = {
        "academic_year_id": str(seeded_context["year"].id),
        "semester_id": str(seeded_context["sem1"].id),
        "department_id": str(seeded_context["dept"].id),
        "class_id": str(seeded_context["cls_y2"].id),
        "section_id": str(seeded_context["sec_a"].id),
        "entries_json": json.dumps(valid_entries),
        "hod_approved": "true",
    }

    # Unapproved publish rejected (400)
    unapproved = client.post(
        "/api/v1/timetables/publish",
        data={**base_form, "hod_approved": "false"},
        files={"file": ("cse_y2_a_v1.png", VALID_PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert unapproved.status_code == 400

    # Invalid extension rejected and nothing recorded
    bad_ext = client.post(
        "/api/v1/timetables/publish",
        data=base_form,
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=headers,
    )
    assert bad_ext.status_code == 400
    assert db_session.execute(select(Timetable)).scalars().all() == []

    # Spoofed JPEG rejected
    spoofed = client.post(
        "/api/v1/timetables/publish",
        data=base_form,
        files={"file": ("fake.jpg", b"not-actually-a-jpeg", "image/jpeg")},
        headers=headers,
    )
    assert spoofed.status_code == 400
    assert db_session.execute(select(TimetableVersion)).scalars().all() == []

    # Oversized file rejected (413)
    oversized = b"\x89PNG\r\n\x1a\n" + (b"0" * (10 * 1024 * 1024 + 100))
    too_big = client.post(
        "/api/v1/timetables/publish",
        data=base_form,
        files={"file": ("huge.png", oversized, "image/png")},
        headers=headers,
    )
    assert too_big.status_code == 413

    # Publish valid PNG -> v1
    pub_v1 = client.post(
        "/api/v1/timetables/publish",
        data={**base_form, "notes": "Initial schedule"},
        files={"file": ("cse_y2_a_v1.png", VALID_PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert pub_v1.status_code == 200, pub_v1.text
    v1_payload = pub_v1.json()
    assert v1_payload["recipient_count"] == 2
    assert v1_payload["published_version"]["version_number"] == 1
    assert v1_payload["published_version"]["is_latest"] is True
    assert v1_payload["published_version"]["verification_status"] == "verified"
    assert v1_payload["published_version"]["hod_approved"] is True
    assert len(v1_payload["published_version"]["entries"]) == 2
    v1_id = v1_payload["published_version"]["id"]

    # Duplicate identical file & entries for same scope rejected with 409
    dup = client.post(
        "/api/v1/timetables/publish",
        data=base_form,
        files={"file": ("cse_y2_a_v1_copy.png", VALID_PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert dup.status_code == 409

    # Publish revised JPEG -> v2, preserving v1
    pub_v2 = client.post(
        "/api/v1/timetables/publish",
        data={**base_form, "notes": "Updated lab timings"},
        files={"file": ("cse_y2_a_v2.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=headers,
    )
    assert pub_v2.status_code == 200
    v2_payload = pub_v2.json()
    assert v2_payload["published_version"]["version_number"] == 2
    assert v2_payload["published_version"]["is_latest"] is True

    versions = v2_payload["timetable"]["versions"]
    assert len(versions) == 2
    assert versions[0]["version_number"] == 2 and versions[0]["is_latest"] is True
    assert versions[1]["version_number"] == 1 and versions[1]["is_latest"] is False

    saved_entries = db_session.execute(
        select(TimetableEntry).where(
            TimetableEntry.timetable_version_id == v2_payload["published_version"]["id"]
        )
    ).scalars().all()
    assert len(saved_entries) == 2

    recipients_v2 = db_session.execute(
        select(TimetableRecipient).where(
            TimetableRecipient.timetable_version_id == v2_payload["published_version"]["id"]
        )
    ).scalars().all()
    assert len(recipients_v2) == 2

    upload_files = list(Path(get_settings().upload_path).iterdir())
    assert len(upload_files) == 2

    assert client.get(f"/api/v1/timetables/versions/{v1_id}/file").status_code == 401
    dl_v1 = client.get(f"/api/v1/timetables/versions/{v1_id}/file", headers=headers)
    assert dl_v1.status_code == 200
    assert dl_v1.content == VALID_PNG_BYTES

    # PDF publish (v3)
    pub_v3 = client.post(
        "/api/v1/timetables/publish",
        data=base_form,
        files={"file": ("cse_y2_a_v3.pdf", VALID_PDF_BYTES, "application/pdf")},
        headers=headers,
    )
    assert pub_v3.status_code == 200
    assert pub_v3.json()["published_version"]["version_number"] == 3

    dash = client.get("/api/v1/dashboard/overview", headers=headers).json()
    assert dash["timetable_status"]["published_timetables"] == 1
    assert dash["timetable_status"]["total_versions_published"] == 3
    activities = db_session.execute(select(ActivityLog)).scalars().all()
    assert len(activities) >= 3


def test_async_extraction_jobs_dedup_cancel_preprocessing_and_error_categories(client, db_session, seeded_context):
    import io
    from PIL import Image
    from app.schemas.timetable import ExtractionMetadataOut, TimetableEntryInput
    from app.services.extraction_job_service import _run_extraction_job
    from app.services.gemini_timetable_service import (
        GeminiExtractionError,
        extract_timetable_with_gemini,
        preprocess_timetable_media,
    )

    # 1. Preprocessing downsizes large RGBA PNG cleanly onto white RGB
    large_img = Image.new("RGBA", (3000, 2000), (245, 235, 220, 200))
    buf = io.BytesIO()
    large_img.save(buf, format="PNG")
    processed_bytes, processed_mime = preprocess_timetable_media(buf.getvalue(), "image/png")
    assert processed_mime in ("image/png", "image/jpeg")
    with Image.open(io.BytesIO(processed_bytes)) as out_img:
        assert max(out_img.size) == 2200
        assert out_img.mode == "RGB"

    # 2. Missing/blank API key raises invalid_api_key immediately without retries
    settings = get_settings()
    orig_key = settings.GEMINI_API_KEY
    try:
        settings.GEMINI_API_KEY = ""
        try:
            extract_timetable_with_gemini(file_bytes=VALID_PNG_BYTES, mime_type="image/png")
            assert False, "Expected GeminiExtractionError for empty API key"
        except GeminiExtractionError as err:
            assert err.category == "invalid_api_key"
    finally:
        settings.GEMINI_API_KEY = orig_key

    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    form_data = {
        "academic_year_id": str(seeded_context["year"].id),
        "semester_id": str(seeded_context["sem1"].id),
        "department_id": str(seeded_context["dept"].id),
        "class_id": str(seeded_context["cls_y2"].id),
        "section_id": str(seeded_context["sec_a"].id),
    }

    # 3. Job creation returns 202 immediately & duplicate clicks reuse active job
    with patch("app.services.extraction_job_service._executor.submit") as mock_submit:
        j1 = client.post(
            "/api/v1/timetables/extraction-jobs",
            data=form_data,
            files={"file": ("async_tt.png", VALID_PNG_BYTES, "image/png")},
            headers=headers,
        )
        assert j1.status_code == 202
        job_id = j1.json()["job_id"]
        assert j1.json()["status"] == "pending"
        assert mock_submit.call_count == 1

        j_dup = client.post(
            "/api/v1/timetables/extraction-jobs",
            data=form_data,
            files={"file": ("async_tt_copy.png", VALID_PNG_BYTES, "image/png")},
            headers=headers,
        )
        assert j_dup.status_code == 202
        assert j_dup.json()["job_id"] == job_id
        assert mock_submit.call_count == 1  # No duplicate job submitted!

        # 4. Run worker cleanly with mocked Gemini -> poll returns completed verified result
        mock_meta = ExtractionMetadataOut(model="gemini-3.1-flash-lite", detected_title="CSE Y2 A")
        mock_entries = [
            TimetableEntryInput(
                sort_order=0,
                day_of_week="Monday",
                period_number=1,
                start_time="09:00",
                end_time="10:00",
                subject_name="Algorithms",
                teacher_name="Prof. Alice Sharma",
                room="Room 101",
                confidence_status="certain",
                needs_manual_review=False,
            )
        ]
        with patch(
            "app.services.extraction_job_service.extract_timetable_with_gemini",
            return_value=(mock_meta, mock_entries),
        ):
            _run_extraction_job(job_id)

        polled = client.get(f"/api/v1/timetables/extraction-jobs/{job_id}", headers=headers)
        assert polled.status_code == 200
        p_data = polled.json()
        assert p_data["status"] == "completed"
        assert p_data["result"]["verification_report"]["verification_status"] == "verified"

        # 5. Cancellation flow
        j_cancel = client.post(
            "/api/v1/timetables/extraction-jobs",
            data=form_data,
            files={"file": ("cancel_tt.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=headers,
        )
        cancel_id = j_cancel.json()["job_id"]
        c_res = client.post(f"/api/v1/timetables/extraction-jobs/{cancel_id}/cancel", headers=headers)
        assert c_res.status_code == 200
        assert c_res.json()["status"] == "cancelled"

        # 6. Failure category persistence (timeout / invalid_api_key)
        j_fail = client.post(
            "/api/v1/timetables/extraction-jobs",
            data=form_data,
            files={"file": ("fail_tt.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=headers,
        )
        fail_id = j_fail.json()["job_id"]
        with patch(
            "app.services.extraction_job_service.extract_timetable_with_gemini",
            side_effect=GeminiExtractionError(
                category="timeout",
                message="Gemini AI timed out while reading the timetable image.",
                status_code=504,
            ),
        ):
            _run_extraction_job(fail_id)

        fail_poll = client.get(f"/api/v1/timetables/extraction-jobs/{fail_id}", headers=headers)
        assert fail_poll.status_code == 200
        assert fail_poll.json()["status"] == "failed"
        assert fail_poll.json()["failure_category"] == "timeout"
        assert "timed out" in fail_poll.json()["error_detail"]


def test_batch_wise_parallel_labs_and_staff_mapping_validation(client, seeded_context):
    """
    Parallel batch lab rotations (B1/B2/B3 at the same time) with distinct faculty & unconfirmed
    or separate lab rooms must NOT trigger false CLASS_PERIOD_OVERLAP or ROOM_OVERLAP, while
    subject-staff mappings resolve teachers cleanly and real batch/teacher/room conflicts still fire.
    """
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    mappings = [
        {"subject_code": "22CS51", "subject_name": "SEPM", "staff_name": "Prof. Alice Sharma", "confirmed": False},
        {"subject_code": "22CSL54", "subject_name": "AI Lab", "staff_name": "Prof. Alice Sharma", "confirmed": False},
        {"subject_code": "22CSMP56", "subject_name": "Mini Project", "staff_name": "Dr. Bob Nair", "confirmed": False},
        {"subject_code": "22CSLXX", "subject_name": "Computer Networks Lab", "staff_name": "Prof. Carol Iyer", "confirmed": False},
    ]

    # Case 1: Tuesday B1/B2/B3 parallel labs (no hardcoded header room LH-6 on labs, room_confirmed=False)
    entries = [
        {
            "sort_order": 0,
            "day_of_week": "Tuesday",
            "period_number": 1,
            "period_range": "1",
            "start_time": "09:00",
            "end_time": "09:50",
            "subject_name": "SEPM",
            "teacher_name": "",
            "batch": None,
            "room": "LH-6",
            "activity_type": "lecture",
            "room_confirmed": True,
            "confidence_status": "certain",
            "needs_manual_review": False,
        },
        {
            "sort_order": 1,
            "day_of_week": "Tuesday",
            "period_number": 2,
            "period_range": "2-4",
            "start_time": "09:50",
            "end_time": "12:25",
            "subject_name": "AI LAB",
            "teacher_name": "",
            "batch": "B1",
            "room": "",
            "session_group": "TUE_P2_P4_LAB",
            "activity_type": "lab",
            "room_confirmed": False,
            "confidence_status": "certain",
            "needs_manual_review": False,
        },
        {
            "sort_order": 2,
            "day_of_week": "Tuesday",
            "period_number": 2,
            "period_range": "2-4",
            "start_time": "09:50",
            "end_time": "12:25",
            "subject_name": "MP LAB",
            "teacher_name": "",
            "batch": "B2",
            "room": "",
            "session_group": "TUE_P2_P4_LAB",
            "activity_type": "lab",
            "room_confirmed": False,
            "confidence_status": "certain",
            "needs_manual_review": False,
        },
        {
            "sort_order": 3,
            "day_of_week": "Tuesday",
            "period_number": 2,
            "period_range": "2-4",
            "start_time": "09:50",
            "end_time": "12:25",
            "subject_name": "CN LAB",
            "teacher_name": "",
            "batch": "B3",
            "room": "",
            "session_group": "TUE_P2_P4_LAB",
            "activity_type": "lab",
            "room_confirmed": False,
            "confidence_status": "certain",
            "needs_manual_review": False,
        },
    ]

    # Note: Prof. Carol Iyer is not assigned to sec_a in seeded_context, so before confirmation it flags
    # TEACHER_NOT_ASSIGNED_TO_CLASS; once mapped/confirmed in the bottom table (confirmed=True), only
    # MISSING_ROOM remains until the HOD confirms lab rooms.
    mappings_confirmed = [{**m, "confirmed": True} for m in mappings]
    res_unconfirmed_rooms = client.post(
        "/api/v1/timetables/validate",
        json={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_a"].id,
            "entries": entries,
            "subject_staff_mappings": mappings_confirmed,
        },
        headers=headers,
    )
    assert res_unconfirmed_rooms.status_code == 200
    data1 = res_unconfirmed_rooms.json()
    rep1 = data1["verification_report"]
    # Zero false CLASS_PERIOD_OVERLAP or ROOM_OVERLAP across B1/B2/B3 parallel labs!
    assert rep1["critical_conflicts"] == []
    assert rep1["verification_status"] == "needs_correction"
    assert {i["code"] for i in rep1["missing_information"]} == {"MISSING_ROOM"}
    # MP LAB resolved via 22CSMP56 Mini Project -> Dr. Bob Nair
    assert data1["entries"][2]["teacher_name"] == "Dr. Bob Nair"
    assert data1["entries"][2]["subject_code"] == "22CSMP56"

    # Case 2: HOD confirms unknown lab rooms (or assigns distinct lab rooms) -> Verified!
    confirmed_entries = [
        {**e, "room_confirmed": True, "room": e["room"] or f"Lab {e['batch']}"}
        for e in entries
    ]
    res_verified = client.post(
        "/api/v1/timetables/validate",
        json={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_a"].id,
            "entries": confirmed_entries,
            "subject_staff_mappings": mappings_confirmed,
        },
        headers=headers,
    )
    assert res_verified.status_code == 200
    assert res_verified.json()["verification_report"]["verification_status"] == "verified"
    assert res_verified.json()["verification_report"]["can_publish"] is True

    # Case 3: Genuine conflicts must still be caught (same batch overlap, teacher overlap, confirmed room overlap)
    bad_entries = [
        {**confirmed_entries[1]},  # B1 AI LAB 09:50-12:25 Prof. Alice Sharma Lab B1
        {
            **confirmed_entries[2],
            "batch": "B1",  # Genuine BATCH_SCHEDULE_CONFLICT with row 0
            "teacher_name": "Prof. Alice Sharma",  # Genuine TEACHER_OVERLAP
            "room": "Lab B1",  # Genuine ROOM_OVERLAP
            "room_confirmed": True,
        },
    ]
    res_bad = client.post(
        "/api/v1/timetables/validate",
        json={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_a"].id,
            "entries": bad_entries,
            "subject_staff_mappings": mappings_confirmed,
        },
        headers=headers,
    )
    assert res_bad.status_code == 200
    bad_codes = {i["code"] for i in res_bad.json()["verification_report"]["critical_conflicts"]}
    assert "BATCH_SCHEDULE_CONFLICT" in bad_codes
    assert "TEACHER_OVERLAP" in bad_codes
    assert "ROOM_OVERLAP" in bad_codes


