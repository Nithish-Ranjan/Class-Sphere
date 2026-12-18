"""Gemini multimodal timetable extraction service with image preprocessing and explicit error handling."""

import base64
import io
import logging
import time
from typing import Callable, List, Literal, Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai._gaos.utils.retries import RetryConfig
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.timetable import (
    ExtractionMetadataOut,
    SubjectStaffMappingItem,
    TimetableEntryInput,
)

logger = logging.getLogger("class_sphere.gemini")

MAX_IMAGE_LONGEST_EDGE = 2200
TRANSIENT_HTTP_CODES = {408, 429, 500, 502, 503, 504}
PERMANENT_AUTH_CODES = {401, 403}


class GeminiExtractionError(Exception):
    """Typed failure raised when Gemini timetable extraction cannot complete."""

    def __init__(self, category: str, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.category = category
        self.message = message
        self.status_code = status_code


class _GeminiMappingSchema(BaseModel):
    subject_code: Optional[str] = Field(
        default=None,
        description="Course/subject code from the mapping table (e.g., 22CS51), or null.",
    )
    subject_name: str = Field(
        default="",
        description="Subject name or abbreviation from the mapping table.",
    )
    staff_name: str = Field(
        default="",
        description="Assigned staff/teacher name(s) from the mapping table.",
    )


class _GeminiSlotSchema(BaseModel):
    day_of_week: str = Field(
        description=(
            "Full weekday name if legible (Monday, Tuesday, Wednesday, Thursday, Friday, "
            "Saturday, Sunday). Leave empty string if unreadable."
        )
    )
    period_number: Optional[int] = Field(
        default=None,
        description="Starting period number as integer (e.g. 2 for a merged P2-P4 lab); null if unclear.",
    )
    period_range: Optional[str] = Field(
        default=None,
        description="Period or merged range label (e.g., '1', '2-4', '7-8', '7-9').",
    )
    start_time: str = Field(
        default="",
        description="Start time normalized to 24-hour HH:MM if clearly legible; otherwise empty string.",
    )
    end_time: str = Field(
        default="",
        description=(
            "End time normalized to 24-hour HH:MM if clearly legible "
            "(for merged cells, use the end time of the LAST covered period); otherwise empty string."
        ),
    )
    subject_name: str = Field(
        default="",
        description="Subject or course name/abbreviation exactly as legible. Leave empty string if missing or unreadable.",
    )
    subject_code: Optional[str] = Field(
        default=None,
        description="Course/subject code if shown or matched in the mapping table, else null.",
    )
    teacher_name: str = Field(
        default="",
        description="Instructor/teacher name from cell or mapping table if explicitly present. Leave empty string if not specified anywhere.",
    )
    batch: Optional[str] = Field(
        default=None,
        description="Student batch identifier if batch-specific (e.g., 'B1', 'B2', 'B3'); null if full-class session.",
    )
    room: Optional[str] = Field(
        default=None,
        description=(
            "Room identifier ONLY if explicitly printed for this slot or header classroom for ordinary lectures. "
            "NEVER copy header classroom onto laboratory ('lab') slots unless explicitly printed for the lab."
        ),
    )
    session_group: Optional[str] = Field(
        default=None,
        description="Shared group identifier for parallel batch rotations in the same block (e.g., 'TUE_P2_P4_LABS'); null otherwise.",
    )
    activity_type: Literal["lecture", "lab", "tutorial", "activity", "proctoring", "other"] = Field(
        default="lecture",
        description="Activity category: 'lab' for laboratory/project lab slots, 'proctoring' for mentoring/proctoring, 'activity' for NSS/P&T/co-curricular, 'tutorial' for tutorials, 'lecture' for ordinary classes.",
    )
    notes: Optional[str] = Field(
        default=None,
        description="Additional schedule note (e.g., Merged multi-period slot, Batch details), else null.",
    )
    confidence_status: Literal["certain", "uncertain"] = Field(
        description="'certain' only if every legible detail is clear; 'uncertain' if anything is blurry, smudged, ambiguous, or missing required details."
    )
    needs_manual_review: bool = Field(
        description="True if any text in this slot is blurry, cut off, missing teacher, or unknown lab room; otherwise False."
    )
    review_reason: Optional[str] = Field(
        default=None,
        description="Short explanation when needs_manual_review is True; otherwise null.",
    )


class _GeminiExtractionSchema(BaseModel):
    detected_title: Optional[str] = Field(
        default=None,
        description="Document title/header if visible in the timetable.",
    )
    detected_department: Optional[str] = Field(
        default=None,
        description="Department name/code visible in the image, if any.",
    )
    detected_class_section: Optional[str] = Field(
        default=None,
        description="Class/semester/section visible in the image, if any.",
    )
    header_classroom: Optional[str] = Field(
        default=None,
        description="Classroom specified in the timetable header (e.g., 'LH-6'), if any.",
    )
    batches_detected: List[str] = Field(
        default_factory=list,
        description="Distinct batch names defined in the timetable (e.g., ['B1', 'B2', 'B3']).",
    )
    subject_staff_mappings: List[_GeminiMappingSchema] = Field(
        default_factory=list,
        description="All rows extracted from the subject-code, subject-name, and staff mapping table at the bottom/side of the timetable.",
    )
    extraction_notes: Optional[str] = Field(
        default=None,
        description="Summary observations about image legibility, merged cells, or layout.",
    )
    unreadable_regions: List[str] = Field(
        default_factory=list,
        description="List of specific days/cells/regions that were blurred, cut off, or illegible.",
    )
    entries: List[_GeminiSlotSchema] = Field(
        default_factory=list,
        description="Ordered list of extracted timetable class slots.",
    )


EXTRACTION_PROMPT = """You are reading an institutional academic timetable uploaded by a Head of Department (HOD).
The timetable may contain:
- Daily rows/columns with a vertical Lunch Break column (skip Lunch itself as a scheduled class).
- A header classroom (e.g., "CLASS ROOM: LH-6") and batch definitions (e.g., "B1", "B2", "B3").
- Merged multi-period cells spanning multiple columns (such as 2-hour lectures like Advanced Aptitude or 3-hour laboratory rotations with arrows `<--- B1 Batch -- AI LAB --->`).
- A separate Subject Code / Subject Name / Staff mapping table at the bottom or side of the sheet.
- Handwritten signatures/stamps at the bottom margin.

Extract the mapping table, metadata, and every scheduled slot into the required JSON schema.

CRITICAL ACCURACY RULES:
1. NEVER invent, guess, or fabricate missing subjects, teachers, rooms, or times.
2. MERGED MULTI-PERIOD SESSIONS: When a single cell (lecture or lab) spans multiple consecutive time columns, emit ONE continuous session with the start_time of the first covered column and end_time of the last covered column, and set period_range (e.g., "2-4", "7-8", "7-9"). Do NOT split a single merged block into duplicate overlapping rows.
3. BATCH-WISE PARALLEL LABS: When a merged time block contains multiple parallel lines for different batches (e.g., B1 — AI LAB, B2 — MP LAB, B3 — CN LAB), emit ONE entry per batch with batch="B1", "B2", "B3", activity_type="lab", and a shared session_group (e.g. "TUE_LAB_BLOCK").
4. ROOM ASSIGNMENT RULE: Use header_classroom (e.g. "LH-6") ONLY for ordinary classroom lectures/activities when no specific room is written in the cell. NEVER copy header_classroom onto laboratory ("lab") slots unless the lab room is explicitly written for that lab! If a lab room is not printed on the sheet, leave room=null and flag needs_manual_review=true with review_reason="Lab room not specified on timetable".
5. STAFF MAPPING RESOLUTION: Extract EVERY row of the bottom Subject-Staff mapping table into subject_staff_mappings. Use that mapping table to populate teacher_name and subject_code for timetable cells (matching abbreviations like MP LAB -> Mini Project, CN LAB -> Computer Networks Lab, NOS -> NoSQL). If neither the cell nor the mapping table lists a teacher (e.g., P & T, NSS/PH/Y, PROCTORING), leave teacher_name="" and set needs_manual_review=true with review_reason="No staff listed in cell or mapping table".
6. Normalize legible times to 24-hour HH:MM and weekday names to full English names (Monday..Sunday)."""


def preprocess_timetable_media(file_bytes: bytes, mime_type: str) -> tuple[bytes, str]:
    """
    Normalize orientation, flatten transparency, and bound extreme image dimensions
    so high-resolution timetable photos upload rapidly without losing small-text clarity.
    """
    if mime_type == "application/pdf":
        return file_bytes, mime_type

    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.split()[3])
                img = background
            elif img.mode != "RGB":
                img = img.convert("RGB")

            width, height = img.size
            longest = max(width, height)
            if longest > MAX_IMAGE_LONGEST_EDGE:
                scale = MAX_IMAGE_LONGEST_EDGE / float(longest)
                new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
                img = img.resize(new_size, Image.Resampling.LANCZOS)

            out_buf = io.BytesIO()
            if mime_type == "image/jpeg":
                img.save(out_buf, format="JPEG", quality=92, optimize=True)
                return out_buf.getvalue(), "image/jpeg"

            img.save(out_buf, format="PNG", optimize=True)
            optimized_bytes = out_buf.getvalue()
            if len(optimized_bytes) > 2_500_000:
                jpg_buf = io.BytesIO()
                img.save(jpg_buf, format="JPEG", quality=92, optimize=True)
                return jpg_buf.getvalue(), "image/jpeg"
            return optimized_bytes, "image/png"
    except Exception as exc:
        logger.warning("Image preprocessing skipped due to PIL decode issue: %s", exc)
        return file_bytes, mime_type


def _is_auth_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code in PERMANENT_AUTH_CODES:
        return True
    msg = str(exc).lower()
    return (
        ("api key" in msg or "api_key" in msg)
        and ("invalid" in msg or "not valid" in msg or "expired" in msg or "permission" in msg)
    )


def _is_rate_limit_error(exc: Exception) -> bool:
    return getattr(exc, "code", None) == 429 or "429" in str(exc) or "rate limit" in str(exc).lower()


def _is_timeout_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "timed out" in msg or "timeout" in msg or isinstance(exc, TimeoutError)


def extract_timetable_with_gemini(
    *,
    file_bytes: bytes,
    mime_type: str,
    on_attempt: Optional[Callable[[int, str], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> tuple[ExtractionMetadataOut, list[TimetableEntryInput]]:
    """
    Preprocess image/PDF and call Gemini Interactions API with explicit timeout
    and bounded retries for transient errors only. Raises GeminiExtractionError on failure.
    """
    settings = get_settings()
    if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
        raise GeminiExtractionError(
            category="invalid_api_key",
            message=(
                "Gemini AI API key is not configured on the backend. "
                "Set GEMINI_API_KEY in backend/.env and restart the server."
            ),
            status_code=503,
        )

    processed_bytes, processed_mime = preprocess_timetable_media(file_bytes, mime_type)
    encoded_b64 = base64.b64encode(processed_bytes).decode("utf-8")
    media_type = "document" if processed_mime == "application/pdf" else "image"

    candidate_models: list[str] = []
    for candidate in (
        settings.GEMINI_MODEL,
        settings.GEMINI_FALLBACK_MODEL,
        "gemini-4-hydrogen",
    ):
        if candidate and candidate not in candidate_models:
            candidate_models.append(candidate)

    client = genai.Client(
        api_key=settings.GEMINI_API_KEY.strip(),
        http_options={"timeout": settings.GEMINI_TIMEOUT_SECONDS * 1000},
    )
    if getattr(client.interactions, "sdk_configuration", None) is not None:
        client.interactions.sdk_configuration.retry_config = RetryConfig(
            strategy="none",
            backoff=None,
            retry_connection_errors=False,
        )

    interaction = None
    used_model = candidate_models[0]
    last_exc: Exception | None = None
    attempt_num = 0

    for model_name in candidate_models:
        if cancel_check and cancel_check():
            raise GeminiExtractionError(
                category="cancelled",
                message="Extraction job was cancelled.",
                status_code=499,
            )

        attempt_num += 1
        if on_attempt:
            on_attempt(attempt_num, model_name)

        try:
            interaction = client.interactions.create(
                model=model_name,
                input=[
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {
                        "type": media_type,
                        "data": encoded_b64,
                        "mime_type": processed_mime,
                    },
                ],
                generation_config={"temperature": 0.1},
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": _GeminiExtractionSchema.model_json_schema(),
                },
                timeout=float(settings.GEMINI_TIMEOUT_SECONDS),
                store=False,
            )
            used_model = model_name
            break
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            logger.warning("Gemini API error on model=%s (code=%s): %s", model_name, code, exc)
            last_exc = exc

            if _is_auth_error(exc):
                raise GeminiExtractionError(
                    category="invalid_api_key",
                    message=(
                        "Gemini API authentication failed. Please verify that GEMINI_API_KEY "
                        "in backend/.env is valid and active."
                    ),
                    status_code=503,
                ) from exc

            if code is not None and 400 <= code < 500 and code not in TRANSIENT_HTTP_CODES:
                raise GeminiExtractionError(
                    category="invalid_response",
                    message=(
                        "Gemini AI could not process this file format or request. "
                        "Please ensure the image is a valid JPG, JPEG, PNG, or PDF."
                    ),
                    status_code=400,
                ) from exc

            if model_name != candidate_models[-1]:
                time.sleep(1.0)
        except Exception as exc:
            logger.warning("Failed to communicate with Gemini API on model=%s: %s", model_name, exc)
            last_exc = exc
            if _is_auth_error(exc):
                raise GeminiExtractionError(
                    category="invalid_api_key",
                    message=(
                        "Gemini API authentication failed. Please verify GEMINI_API_KEY in backend/.env."
                    ),
                    status_code=503,
                ) from exc
            if model_name != candidate_models[-1]:
                time.sleep(1.0)

    if interaction is None:
        if last_exc is not None and _is_rate_limit_error(last_exc):
            raise GeminiExtractionError(
                category="rate_limited",
                message="Gemini AI rate limit reached. Please wait a few moments and retry.",
                status_code=429,
            ) from last_exc
        if last_exc is not None and _is_timeout_error(last_exc):
            raise GeminiExtractionError(
                category="timeout",
                message=(
                    "Gemini AI timed out while reading the timetable image. "
                    "You can retry extraction or enter the schedule manually."
                ),
                status_code=504,
            ) from last_exc
        raise GeminiExtractionError(
            category="service_unavailable",
            message=(
                "Gemini AI service is currently unavailable or unreachable. "
                "Check internet connectivity or try again shortly."
            ),
            status_code=503,
        ) from last_exc

    raw_text = getattr(interaction, "output_text", None)
    if not raw_text:
        raise GeminiExtractionError(
            category="invalid_response",
            message="Gemini AI returned an empty response. Please retry with a clearer timetable image.",
            status_code=502,
        )

    try:
        parsed = _GeminiExtractionSchema.model_validate_json(raw_text)
    except Exception as exc:
        logger.warning("Gemini returned non-conforming JSON: %s", exc)
        raise GeminiExtractionError(
            category="invalid_response",
            message="Gemini AI returned an unexpected response format. Please retry extraction.",
            status_code=502,
        ) from exc

    metadata = ExtractionMetadataOut(
        model=used_model,
        detected_title=parsed.detected_title,
        detected_department=parsed.detected_department,
        detected_class_section=parsed.detected_class_section,
        header_classroom=parsed.header_classroom.strip() if parsed.header_classroom else None,
        batches_detected=[b.strip().upper() for b in parsed.batches_detected if b and b.strip()],
        subject_staff_mappings=[
            SubjectStaffMappingItem(
                subject_code=m.subject_code.strip() if m.subject_code else None,
                subject_name=(m.subject_name or "").strip(),
                staff_name=(m.staff_name or "").strip(),
            )
            for m in parsed.subject_staff_mappings
            if (m.subject_name or "").strip() or (m.subject_code or "").strip()
        ],
        extraction_notes=parsed.extraction_notes,
        unreadable_regions=parsed.unreadable_regions,
    )

    entries: list[TimetableEntryInput] = []
    for idx, slot in enumerate(parsed.entries):
        is_lab = slot.activity_type == "lab" or "lab" in (slot.subject_name or "").lower()
        raw_room = slot.room.strip() if slot.room else None
        if (
            is_lab
            and raw_room
            and metadata.header_classroom
            and raw_room.lower() in metadata.header_classroom.lower()
        ):
            raw_room = None

        flagged_review = slot.needs_manual_review or slot.confidence_status == "uncertain"
        if is_lab and not raw_room:
            flagged_review = True

        entries.append(
            TimetableEntryInput(
                sort_order=idx,
                day_of_week=(slot.day_of_week or "").strip(),
                period_number=slot.period_number,
                period_range=(
                    slot.period_range.strip()
                    if slot.period_range
                    else (str(slot.period_number) if slot.period_number else None)
                ),
                start_time=(slot.start_time or "").strip(),
                end_time=(slot.end_time or "").strip(),
                subject_name=(slot.subject_name or "").strip(),
                subject_code=slot.subject_code.strip() if slot.subject_code else None,
                teacher_name=(slot.teacher_name or "").strip(),
                batch=slot.batch.strip().upper() if slot.batch and slot.batch.strip() else None,
                room=raw_room,
                session_group=slot.session_group.strip() if slot.session_group else None,
                activity_type="lab" if is_lab else slot.activity_type,
                room_confirmed=bool(raw_room),
                notes=slot.notes.strip() if slot.notes else None,
                confidence_status="uncertain" if flagged_review else "certain",
                needs_manual_review=flagged_review,
                review_reason=(
                    slot.review_reason.strip()
                    if slot.review_reason
                    else (
                        "Lab room not specified on timetable — confirm manually."
                        if is_lab and not raw_room
                        else None
                    )
                ),
            )
        )

    return metadata, entries
