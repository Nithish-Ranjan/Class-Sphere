"""Focused tests for Gemini timetable extraction error classification, fallback, and API flow."""

import json
import socket
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.services import gemini_timetable_service as gts
from app.services.gemini_timetable_service import (
    GeminiExtractionError,
    extract_timetable_with_gemini,
)

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


class _FakeStatusError(Exception):
    """Mimics google-genai 2.33.0 Interactions errors where status_code is set and code is None."""

    def __init__(self, message: str, status_code: int | None = None, code=None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def _fake_settings(**overrides):
    defaults = {
        "GEMINI_API_KEY": "AQ.FakeTestKeyValue1234567890",
        "GEMINI_MODEL": "gemini-3.5-flash-lite",
        "GEMINI_FALLBACK_MODEL": "gemini-3.1-flash-lite",
        "GEMINI_TIMEOUT_SECONDS": 90,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _sample_timetable_json() -> str:
    payload = {
        "detected_title": "Class 5 - Section A Timetable 2026-2027",
        "detected_department": "CSE",
        "detected_class_section": "5A",
        "header_classroom": "LH-5",
        "batches_detected": ["B1", "B2"],
        "subject_staff_mappings": [
            {
                "subject_code": "CS201",
                "subject_name": "Algorithms",
                "staff_name": "Prof. Alice Sharma",
            },
            {
                "subject_code": "CS205L",
                "subject_name": "AI Lab",
                "staff_name": "Prof. Alice Sharma, Dr. Bob Nair",
            },
        ],
        "extraction_notes": "Clean image",
        "unreadable_regions": [],
        "entries": [
            {
                "day_of_week": "Monday",
                "period_number": 1,
                "period_range": "1",
                "start_time": "09:00",
                "end_time": "10:00",
                "subject_name": "Algorithms",
                "subject_code": "CS201",
                "teacher_name": "Prof. Alice Sharma",
                "batch": None,
                "room": "LH-5",
                "session_group": None,
                "activity_type": "lecture",
                "notes": None,
                "confidence_status": "certain",
                "needs_manual_review": False,
                "review_reason": None,
            },
            {
                "day_of_week": "Tuesday",
                "period_number": 2,
                "period_range": "2-4",
                "start_time": "10:15",
                "end_time": "13:15",
                "subject_name": "AI Lab",
                "subject_code": "CS205L",
                "teacher_name": "Prof. Alice Sharma, Dr. Bob Nair",
                "batch": "B1",
                "room": "LAB-01",
                "session_group": "TUE_P2_P4_LAB",
                "activity_type": "lab",
                "notes": "Parallel batch lab",
                "confidence_status": "certain",
                "needs_manual_review": False,
                "review_reason": None,
            },
        ],
    }
    return json.dumps(payload)


def _mock_client_with_side_effect(side_effect):
    client = MagicMock()
    client.interactions.sdk_configuration = SimpleNamespace(retry_config=None)
    client.interactions.create.side_effect = side_effect
    return client


def _login_hod(client):
    return client.post(
        "/api/v1/auth/login",
        json={"email": "hod.test@classsphere.edu", "password": "SecurePass123!"},
    )


def test_missing_api_key_fails_clearly():
    with patch.object(gts, "get_settings", return_value=_fake_settings(GEMINI_API_KEY="   ")):
        with pytest.raises(GeminiExtractionError) as exc_info:
            extract_timetable_with_gemini(file_bytes=VALID_PNG_BYTES, mime_type="image/png")

    assert exc_info.value.category == "invalid_api_key"
    assert exc_info.value.status_code == 503
    assert "not configured" in exc_info.value.message.lower()


def test_invalid_api_key_fails_fast_with_status_code_and_redacts_secrets():
    err = _FakeStatusError(
        "Error code: 401 - API key not valid: AQ.SecretShouldNeverLeak987654321",
        status_code=401,
        code=None,
    )
    mock_client = _mock_client_with_side_effect(err)
    attempts = []

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
        patch.object(gts.time, "sleep") as sleep_mock,
    ):
        with pytest.raises(GeminiExtractionError) as exc_info:
            extract_timetable_with_gemini(
                file_bytes=VALID_PNG_BYTES,
                mime_type="image/png",
                on_attempt=lambda n, m: attempts.append((n, m)),
            )

    assert exc_info.value.category == "invalid_api_key"
    assert exc_info.value.status_code == 503
    assert len(attempts) == 1
    assert mock_client.interactions.create.call_count == 1
    sleep_mock.assert_not_called()
    assert "AQ.SecretShouldNeverLeak" not in exc_info.value.message


def test_quota_exceeded_fails_fast_without_wasted_retries():
    err = _FakeStatusError(
        "Error code: 429 - RESOURCE_EXHAUSTED: You exceeded your current quota, check billing details.",
        status_code=429,
        code=None,
    )
    mock_client = _mock_client_with_side_effect(err)

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
        patch.object(gts.time, "sleep") as sleep_mock,
    ):
        with pytest.raises(GeminiExtractionError) as exc_info:
            extract_timetable_with_gemini(file_bytes=VALID_PNG_BYTES, mime_type="image/png")

    assert exc_info.value.category == "quota_exceeded"
    assert exc_info.value.status_code == 429
    assert mock_client.interactions.create.call_count == 1
    sleep_mock.assert_not_called()


def test_network_unavailable_classified_separately_and_fails_fast():
    err = socket.gaierror(11001, "getaddrinfo failed")
    mock_client = _mock_client_with_side_effect(err)

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
    ):
        with pytest.raises(GeminiExtractionError) as exc_info:
            extract_timetable_with_gemini(file_bytes=VALID_PNG_BYTES, mime_type="image/png")

    assert exc_info.value.category == "network_error"
    assert exc_info.value.status_code == 503
    assert "network or dns" in exc_info.value.message.lower()
    assert mock_client.interactions.create.call_count == 1


def test_503_high_demand_retries_once_then_falls_back_to_next_model():
    high_demand = _FakeStatusError(
        "Error code: 503 - {'error': {'message': 'gemini-3.5-flash-lite is currently experiencing high demand', 'code': 'service_unavailable'}}",
        status_code=503,
        code=None,
    )
    ok_resp = SimpleNamespace(output_text=_sample_timetable_json())
    mock_client = _mock_client_with_side_effect([high_demand, high_demand, ok_resp])
    attempts = []

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
        patch.object(gts.time, "sleep"),
    ):
        metadata, entries = extract_timetable_with_gemini(
            file_bytes=VALID_PNG_BYTES,
            mime_type="image/png",
            on_attempt=lambda n, m: attempts.append((n, m)),
        )

    assert metadata.model == "gemini-3.1-flash-lite"
    assert len(entries) == 2
    assert attempts == [
        (1, "gemini-3.5-flash-lite"),
        (2, "gemini-3.5-flash-lite"),
        (3, "gemini-3.1-flash-lite"),
    ]
    assert entries[0].room == "LH-5"
    assert entries[1].room == "LAB-01"
    assert entries[1].batch == "B1"
    assert entries[1].teacher_name == "Prof. Alice Sharma, Dr. Bob Nair"


def test_503_across_all_models_reports_google_high_demand_not_internet_fault():
    high_demand = _FakeStatusError(
        "Error code: 503 - {'error': {'message': 'model is currently experiencing high demand', 'code': 'service_unavailable'}}",
        status_code=503,
        code=None,
    )
    mock_client = _mock_client_with_side_effect(high_demand)

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
        patch.object(gts.time, "sleep"),
    ):
        with pytest.raises(GeminiExtractionError) as exc_info:
            extract_timetable_with_gemini(file_bytes=VALID_PNG_BYTES, mime_type="image/png")

    assert exc_info.value.category == "service_unavailable"
    assert exc_info.value.status_code == 503
    assert "http 503" in exc_info.value.message.lower()
    assert "high demand" in exc_info.value.message.lower()
    assert "not necessarily at fault" in exc_info.value.message.lower()
    # 4 candidate models * 2 bounded attempts each = 8 max calls (never infinite)
    assert mock_client.interactions.create.call_count == 8


def test_404_retired_model_skips_directly_to_fallback_and_reports_model_not_found():
    not_found = _FakeStatusError(
        "Error code: 404 - This model is no longer available to new users.",
        status_code=404,
        code=None,
    )
    ok_resp = SimpleNamespace(output_text=_sample_timetable_json())
    mock_client = _mock_client_with_side_effect([not_found, ok_resp])
    attempts = []

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
        patch.object(gts.time, "sleep") as sleep_mock,
    ):
        metadata, _entries = extract_timetable_with_gemini(
            file_bytes=VALID_PNG_BYTES,
            mime_type="image/png",
            on_attempt=lambda n, m: attempts.append((n, m)),
        )

    assert metadata.model == "gemini-3.1-flash-lite"
    assert attempts == [(1, "gemini-3.5-flash-lite"), (2, "gemini-3.1-flash-lite")]
    sleep_mock.assert_not_called()

    # When every candidate returns 404, surface model_not_found
    mock_client_all_404 = _mock_client_with_side_effect(not_found)
    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client_all_404),
        patch.object(gts.time, "sleep") as sleep_mock_2,
    ):
        with pytest.raises(GeminiExtractionError) as exc_info:
            extract_timetable_with_gemini(file_bytes=VALID_PNG_BYTES, mime_type="image/png")

    assert exc_info.value.category == "model_not_found"
    assert exc_info.value.status_code == 503
    assert mock_client_all_404.interactions.create.call_count == 4
    sleep_mock_2.assert_not_called()


def test_secret_redaction_helper():
    raw = "Failed for key=AIzaSyTest1234567890abcdef and bearer AQ.Ab8RN6ExampleTokenValue"
    redacted = gts._redact_secrets(raw)
    assert "AIzaSyTest" not in redacted
    assert "AQ.Ab8RN6" not in redacted
    assert "[REDACTED" in redacted


def test_extract_validate_and_assign_to_other_section_preserves_faculty_and_rooms(client, seeded_context):
    token = _login_hod(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    ok_resp = SimpleNamespace(output_text=_sample_timetable_json())
    mock_client = _mock_client_with_side_effect([ok_resp])

    extract_form = {
        "academic_year_id": str(seeded_context["year"].id),
        "semester_id": str(seeded_context["sem1"].id),
        "department_id": str(seeded_context["dept"].id),
        "class_id": str(seeded_context["cls_y2"].id),
        "section_id": str(seeded_context["sec_b"].id),
    }

    with (
        patch.object(gts, "get_settings", return_value=_fake_settings()),
        patch.object(gts.genai, "Client", return_value=mock_client),
    ):
        ext_res = client.post(
            "/api/v1/timetables/extract",
            data=extract_form,
            files={"file": ("5a_timetable.png", VALID_PNG_BYTES, "image/png")},
            headers=headers,
        )

    assert ext_res.status_code == 200, ext_res.text
    ext_body = ext_res.json()
    assert ext_body["extraction_metadata"]["model"] == "gemini-3.5-flash-lite"
    assert ext_body["extraction_metadata"]["header_classroom"] == "LH-5"
    assert len(ext_body["entries"]) == 2

    algo = next(e for e in ext_body["entries"] if e["subject_name"] == "Algorithms")
    lab = next(e for e in ext_body["entries"] if e["subject_name"] == "AI Lab")
    assert algo["room"] == "LH-5"
    assert algo["teacher_name"] == "Prof. Alice Sharma"
    assert lab["room"] == "LAB-01"
    assert lab["batch"] == "B1"
    assert lab["activity_type"] == "lab"
    assert "Prof. Alice Sharma" in lab["teacher_name"]
    assert "Dr. Bob Nair" in lab["teacher_name"]

    # Validate the extracted timetable assigned to Section B
    val_res = client.post(
        "/api/v1/timetables/validate",
        json={
            "academic_year_id": seeded_context["year"].id,
            "semester_id": seeded_context["sem1"].id,
            "department_id": seeded_context["dept"].id,
            "class_id": seeded_context["cls_y2"].id,
            "section_id": seeded_context["sec_b"].id,
            "entries": ext_body["entries"],
            "subject_staff_mappings": ext_body["extraction_metadata"]["subject_staff_mappings"],
        },
        headers=headers,
    )
    assert val_res.status_code == 200, val_res.text
    val_body = val_res.json()
    assert len(val_body["entries"]) == 2
    assert val_body["entries"][0]["room"] == "LH-5"
    assert val_body["entries"][1]["room"] == "LAB-01"
