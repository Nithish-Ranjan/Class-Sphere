"""Batch-aware deterministic validation engine and subject-staff mapping resolver."""

from datetime import datetime, timezone
import re
from typing import Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.timetable import Timetable, TimetableEntry, TimetableVersion
from app.schemas.timetable import (
    SubjectStaffMappingItem,
    TimetableEntryInput,
    TimetableEntryOut,
    ValidationIssueOut,
    VerificationReportOut,
)
from app.services.academic_service import validate_academic_scope

CANONICAL_DAYS: dict[str, str] = {
    "mon": "Monday",
    "monday": "Monday",
    "tue": "Tuesday",
    "tues": "Tuesday",
    "tuesday": "Tuesday",
    "wed": "Wednesday",
    "wednesday": "Wednesday",
    "thu": "Thursday",
    "thur": "Thursday",
    "thurs": "Thursday",
    "thursday": "Thursday",
    "fri": "Friday",
    "friday": "Friday",
    "sat": "Saturday",
    "saturday": "Saturday",
    "sun": "Sunday",
    "sunday": "Sunday",
}

PLACEHOLDER_VALUES = {"", "tbd", "tba", "n/a", "na", "none", "unknown", "?", "??", "---", "-"}
NON_INDIVIDUAL_STAFF_LABELS = {
    "external agency",
    "guest faculty",
    "visiting faculty",
    "training & placement cell",
    "t&p cell",
    "placement cell",
    "nss coordinator",
    "proctor team",
    "dept. proctors",
    "institutional activity",
    "co-curricular coordinator",
}

TIME_24_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
TIME_12_RE = re.compile(r"^(1[0-2]|0?\d):([0-5]\d)\s*(am|pm)$", re.IGNORECASE)
GENERIC_SUBJECT_STOPWORDS = {"lab", "laboratory", "theory", "practical", "class", "course"}


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).lower()


def _normalize_alnum(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _strip_teacher_titles(name: str) -> str:
    cleaned = re.sub(r"\b(dr|prof|mr|mrs|ms|miss|shri|smt)\.?\s*", " ", _normalize_alnum(name))
    return re.sub(r"\s+", " ", cleaned).strip()


def _split_staff_names(staff_str: str) -> list[str]:
    """Split co-taught staff lists like 'Ms. Manjula K / Mr. Sreenivasa M'."""
    parts = re.split(r"[/&,]|\band\b", staff_str or "", flags=re.IGNORECASE)
    return [p.strip() for p in parts if p and p.strip()]


def _normalize_batch(batch: Optional[str]) -> str:
    cleaned = re.sub(r"\bbatch\b", "", (batch or ""), flags=re.IGNORECASE).strip().upper()
    if not cleaned or cleaned in {"ALL", "FULL", "FULL CLASS", "COMMON"}:
        return "ALL"
    return cleaned


def _subject_acronym(name: str) -> str:
    tokens = [
        tok for tok in _normalize_alnum(name).split()
        if tok and tok not in GENERIC_SUBJECT_STOPWORDS
    ]
    if not tokens:
        return ""
    if len(tokens) == 1:
        return tokens[0][:3]
    return "".join(t[0] for t in tokens)


def _match_subject_to_mapping(
    subject_code: Optional[str],
    subject_name: str,
    mappings: list[SubjectStaffMappingItem],
) -> Optional[SubjectStaffMappingItem]:
    """Match a timetable cell's code/name/abbreviation against the extracted staff mapping table."""
    if not mappings:
        return None

    norm_code = _normalize_alnum(subject_code or "")
    norm_subj = _normalize_alnum(subject_name)
    if norm_code:
        for m in mappings:
            if m.subject_code and _normalize_alnum(m.subject_code) == norm_code:
                return m

    if not norm_subj:
        return None

    # Exact normalized name match
    for m in mappings:
        if _normalize_alnum(m.subject_name) == norm_subj:
            return m

    # Stripped-suffix & lab-aware match (e.g., "MP LAB" -> "Mini Project", "CN LAB" -> "Computer Networks Lab", "NOS" -> "NoSQL")
    subj_is_lab = "lab" in norm_subj.split()
    subj_core = " ".join(t for t in norm_subj.split() if t not in GENERIC_SUBJECT_STOPWORDS)
    subj_acro = _subject_acronym(subject_name)

    best_candidate: Optional[SubjectStaffMappingItem] = None
    best_score = 0

    for m in mappings:
        m_norm = _normalize_alnum(m.subject_name)
        m_is_lab = "lab" in m_norm.split() or "project" in m_norm.split()
        m_core = " ".join(t for t in m_norm.split() if t not in GENERIC_SUBJECT_STOPWORDS)
        m_acro = _subject_acronym(m.subject_name)

        score = 0
        if subj_core and m_core and subj_core == m_core:
            score = 90
        elif subj_core and m_core and len(subj_core) >= 3 and (m_core.startswith(subj_core) or subj_core.startswith(m_core)):
            score = 75
        elif subj_core and m_acro and subj_core == m_acro:
            score = 80
        elif subj_acro and m_acro and len(subj_acro) >= 2 and subj_acro == m_acro:
            score = 70

        if score > 0 and subj_is_lab == m_is_lab:
            score += 15

        if score > best_score:
            best_score = score
            best_candidate = m

    return best_candidate if best_score >= 70 else None


def _parse_time_to_minutes(raw: str) -> tuple[Optional[int], str]:
    """Parse HH:MM (24h) or H:MM AM/PM into minutes since midnight and normalized HH:MM."""
    text = (raw or "").strip()
    if not text:
        return None, ""

    m24 = TIME_24_RE.match(text)
    if m24:
        hour, minute = int(m24.group(1)), int(m24.group(2))
        return hour * 60 + minute, f"{hour:02d}:{minute:02d}"

    m12 = TIME_12_RE.match(text)
    if m12:
        hour, minute, meridiem = int(m12.group(1)), int(m12.group(2)), m12.group(3).lower()
        if meridiem == "am":
            hour = 0 if hour == 12 else hour
        else:
            hour = 12 if hour == 12 else hour + 12
        return hour * 60 + minute, f"{hour:02d}:{minute:02d}"

    return None, text


def _intervals_overlap(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    return start_a < end_b and start_b < end_a


def _match_teacher_profile(
    teacher_name: str,
    teachers: list[TeacherProfile],
) -> Optional[TeacherProfile]:
    """Match an instructor name (including co-taught / punctuated formats) against active faculty DB."""
    norm = _normalize_text(teacher_name)
    if not norm:
        return None

    for candidate_name in [teacher_name, *_split_staff_names(teacher_name)]:
        c_norm = _normalize_text(candidate_name)
        for t in teachers:
            if _normalize_text(t.full_name) == c_norm:
                return t

        stripped = _strip_teacher_titles(candidate_name)
        if stripped:
            matches = [t for t in teachers if _strip_teacher_titles(t.full_name) == stripped]
            if len(matches) == 1:
                return matches[0]

    return None


def resolve_subject_staff_mappings(
    mappings: list[SubjectStaffMappingItem],
    teachers: list[TeacherProfile],
    assigned_teacher_ids: set[int],
) -> list[SubjectStaffMappingItem]:
    """Match extracted subject-staff mapping table rows against active faculty database records."""
    resolved: list[SubjectStaffMappingItem] = []
    for item in mappings:
        staff = (item.staff_name or "").strip()
        if not staff:
            resolved.append(
                item.model_copy(
                    update={
                        "matched_teacher_id": None,
                        "matched_teacher_name": None,
                        "match_status": "missing",
                    }
                )
            )
            continue

        matched: Optional[TeacherProfile] = None
        if item.matched_teacher_id is not None:
            matched = next((t for t in teachers if t.id == item.matched_teacher_id), None)
        if matched is None:
            matched = _match_teacher_profile(staff, teachers)

        if matched is not None:
            status_val = (
                "matched_assigned" if matched.id in assigned_teacher_ids else "matched_unassigned"
            )
            resolved.append(
                item.model_copy(
                    update={
                        "matched_teacher_id": matched.id,
                        "matched_teacher_name": matched.full_name,
                        "match_status": status_val,
                    }
                )
            )
        else:
            resolved.append(
                item.model_copy(
                    update={
                        "matched_teacher_id": None,
                        "matched_teacher_name": None,
                        "match_status": "external_or_unlinked",
                    }
                )
            )
    return resolved


def validate_timetable_entries(
    db: Session,
    *,
    academic_year_id: int,
    semester_id: Optional[int] = None,
    department_id: int,
    class_id: int,
    section_id: int,
    entries: list[TimetableEntryInput],
    subject_staff_mappings: list[SubjectStaffMappingItem] | None = None,
) -> tuple[list[TimetableEntryOut], VerificationReportOut, list[SubjectStaffMappingItem]]:
    """
    Deterministically validate batch-aware timetable entries against academic scope,
    subject-staff mappings, faculty records, and intra-/cross-section scheduling rules.
    """
    critical_conflicts: list[ValidationIssueOut] = []
    warnings: list[ValidationIssueOut] = []
    missing_information: list[ValidationIssueOut] = []
    row_issues: dict[int, list[str]] = {idx: [] for idx in range(len(entries))}

    def add_issue(
        bucket: list[ValidationIssueOut],
        *,
        code: str,
        severity: str,
        category: str,
        message: str,
        rows: list[int] | None = None,
    ) -> None:
        bucket.append(
            ValidationIssueOut(
                code=code,
                severity=severity,  # type: ignore[arg-type]
                category=category,
                message=message,
                row_indices=rows or [],
            )
        )
        for r in rows or []:
            if r in row_issues:
                row_issues[r].append(message)

    resolved_semester_id: Optional[int] = semester_id
    try:
        _yr, _sem, _dept, _cls, _sec = validate_academic_scope(
            db,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            department_id=department_id,
            class_id=class_id,
            section_id=section_id,
        )
        resolved_semester_id = _sem.id
    except Exception as exc:
        detail = getattr(exc, "detail", "Invalid academic year, department, class, or section.")
        add_issue(
            critical_conflicts,
            code="INVALID_ACADEMIC_SCOPE",
            severity="critical",
            category="Invalid Academic Assignment",
            message=str(detail),
        )

    if len(entries) == 0:
        add_issue(
            critical_conflicts,
            code="EMPTY_TIMETABLE",
            severity="critical",
            category="Missing Entries",
            message="No timetable entries were extracted or provided. Add at least one valid schedule slot.",
        )

    all_teachers = list(
        db.execute(select(TeacherProfile).where(TeacherProfile.is_active.is_(True))).scalars().all()
    )
    section_assignments = list(
        db.execute(
            select(TeacherAssignment).where(
                TeacherAssignment.academic_year_id == academic_year_id,
                TeacherAssignment.semester_id == resolved_semester_id,
                TeacherAssignment.class_id == class_id,
                TeacherAssignment.section_id == section_id,
            )
        )
        .scalars()
        .all()
    )
    assigned_teacher_ids = {a.teacher_id for a in section_assignments}

    resolved_mappings = resolve_subject_staff_mappings(
        list(subject_staff_mappings or []),
        all_teachers,
        assigned_teacher_ids,
    )

    unlinked_mapping_names = [
        m.staff_name for m in resolved_mappings if m.match_status == "external_or_unlinked" and m.staff_name
    ]
    if unlinked_mapping_names:
        add_issue(
            warnings,
            code="UNLINKED_MAPPING_STAFF",
            severity="warning",
            category="Faculty Directory Mapping",
            message=(
                "Staff listed in the timetable mapping table not yet linked in the Faculty DB: "
                f"{', '.join(dict.fromkeys(unlinked_mapping_names))}. "
                "You can map them in the Subject & Teacher Mapping section or keep the timetable staff names."
            ),
        )

    other_entries = list(
        db.execute(
            select(TimetableEntry, Timetable)
            .join(TimetableVersion, TimetableEntry.timetable_version_id == TimetableVersion.id)
            .join(Timetable, Timetable.current_version_id == TimetableVersion.id)
            .options(
                joinedload(Timetable.academic_class),
                joinedload(Timetable.section),
            )
            .where(
                Timetable.academic_year_id == academic_year_id,
                Timetable.semester_id == resolved_semester_id,
                ~((Timetable.class_id == class_id) & (Timetable.section_id == section_id)),
            )
        ).all()
    )

    normalized_rows: list[dict] = []
    successfully_extracted_count = 0
    review_required_count = 0
    resolved_entries_data: list[dict] = []

    for idx, entry in enumerate(entries):
        raw_day = (entry.day_of_week or "").strip()
        canonical_day = CANONICAL_DAYS.get(raw_day.lower(), "")
        start_min, norm_start = _parse_time_to_minutes(entry.start_time)
        end_min, norm_end = _parse_time_to_minutes(entry.end_time)
        subject = (entry.subject_name or "").strip()
        subject_code = entry.subject_code.strip() if entry.subject_code else None
        teacher_name = (entry.teacher_name or "").strip()
        batch_norm = _normalize_batch(entry.batch)
        is_lab = entry.activity_type == "lab" or "lab" in subject.lower()
        activity_type = "lab" if is_lab else entry.activity_type
        room = (entry.room or "").strip()

        # Resolve missing teacher / subject_code from extracted bottom mapping table
        mapped_item = _match_subject_to_mapping(subject_code, subject, resolved_mappings)
        if mapped_item:
            if not teacher_name and mapped_item.staff_name:
                teacher_name = mapped_item.matched_teacher_name or mapped_item.staff_name
            if not subject_code and mapped_item.subject_code:
                subject_code = mapped_item.subject_code

        matched_teacher: Optional[TeacherProfile] = None
        if entry.teacher_id is not None:
            matched_teacher = next((t for t in all_teachers if t.id == entry.teacher_id), None)
        if matched_teacher is None:
            matched_teacher = _match_teacher_profile(teacher_name, all_teachers)
        if matched_teacher is None and mapped_item and mapped_item.matched_teacher_id is not None:
            matched_teacher = next((t for t in all_teachers if t.id == mapped_item.matched_teacher_id), None)
            if matched_teacher and not teacher_name:
                teacher_name = matched_teacher.full_name

        matched_teacher_id = matched_teacher.id if matched_teacher else None

        if not canonical_day:
            add_issue(
                critical_conflicts,
                code="INVALID_DAY",
                severity="critical",
                category="Missing Information",
                message=f"Row {idx + 1}: Day of week '{raw_day or 'blank'}' is missing or invalid.",
                rows=[idx],
            )

        valid_time_range = True
        if start_min is None or end_min is None:
            valid_time_range = False
            add_issue(
                critical_conflicts,
                code="INVALID_TIME_FORMAT",
                severity="critical",
                category="Invalid Start/End Time",
                message=(
                    f"Row {idx + 1} ({canonical_day or raw_day or 'Slot'}): "
                    "Start time or end time is missing or unreadable (use HH:MM, e.g., 09:00)."
                ),
                rows=[idx],
            )
        elif start_min >= end_min:
            valid_time_range = False
            add_issue(
                critical_conflicts,
                code="START_AFTER_END",
                severity="critical",
                category="Invalid Start/End Time",
                message=(
                    f"Row {idx + 1} ({canonical_day or raw_day}): "
                    f"Start time ({norm_start}) must be earlier than end time ({norm_end})."
                ),
                rows=[idx],
            )
        elif start_min < 6 * 60 or end_min > 22 * 60:
            add_issue(
                warnings,
                code="UNUSUAL_HOURS",
                severity="warning",
                category="Timing Warning",
                message=(
                    f"Row {idx + 1} ({canonical_day or raw_day}): "
                    f"Class time {norm_start}–{norm_end} falls outside standard 06:00–22:00 hours."
                ),
                rows=[idx],
            )

        if _normalize_text(subject) in PLACEHOLDER_VALUES:
            add_issue(
                critical_conflicts,
                code="MISSING_SUBJECT",
                severity="critical",
                category="Missing Subject",
                message=f"Row {idx + 1} ({canonical_day or 'Slot'}): Subject name is missing or unreadable.",
                rows=[idx],
            )

        # Missing teacher check (required for lecture/lab; institutional activities like P&T/NSS/PROCTORING require HOD confirmation)
        is_missing_teacher = _normalize_text(teacher_name) in PLACEHOLDER_VALUES
        row_needs_review = entry.needs_manual_review or entry.confidence_status == "uncertain"
        row_review_reason = entry.review_reason

        if is_missing_teacher:
            if activity_type in ("lecture", "lab"):
                add_issue(
                    critical_conflicts,
                    code="MISSING_TEACHER",
                    severity="critical",
                    category="Missing Teacher Assignment",
                    message=(
                        f"Row {idx + 1} ({canonical_day or 'Slot'} - {subject or 'Slot'}): "
                        "Teacher assignment is missing."
                    ),
                    rows=[idx],
                )
            elif row_needs_review:
                add_issue(
                    missing_information,
                    code="MISSING_ACTIVITY_STAFF",
                    severity="missing_info",
                    category="Activity / Non-Teaching Slot Confirmation",
                    message=(
                        f"Row {idx + 1} ({canonical_day or 'Slot'} - {subject or 'Slot'}): "
                        "No dedicated teacher listed — confirm activity/proctoring slot or assign staff."
                    ),
                    rows=[idx],
                )
                row_needs_review = True
                if not row_review_reason:
                    row_review_reason = "No staff listed for activity/proctoring slot — confirm manually."
        elif matched_teacher is not None and matched_teacher.id not in assigned_teacher_ids:
            # If the teacher exists in DB and is NOT assigned to this class/section:
            # Reject as critical ONLY when not explicitly confirmed from mapping table
            if not (mapped_item and mapped_item.confirmed):
                add_issue(
                    critical_conflicts,
                    code="TEACHER_NOT_ASSIGNED_TO_CLASS",
                    severity="critical",
                    category="Invalid Class Assignment",
                    message=(
                        f"Row {idx + 1}: {matched_teacher.full_name} is not assigned to this "
                        "class and section in the faculty assignments table."
                    ),
                    rows=[idx],
                )
        row_has_unconfirmed_info = False
        if matched_teacher is None and mapped_item is not None:
            if not mapped_item.confirmed:
                add_issue(
                    missing_information,
                    code="STAFF_MAPPING_UNLINKED",
                    severity="missing_info",
                    category="Faculty Directory Mapping",
                    message=(
                        f"Row {idx + 1} ({subject or 'Slot'}): '{teacher_name}' from the subject-staff table "
                        "is not linked to a faculty profile — map to an existing teacher or confirm."
                    ),
                    rows=[idx],
                )
                row_has_unconfirmed_info = True
        elif matched_teacher is None and not is_missing_teacher:
            add_issue(
                critical_conflicts,
                code="TEACHER_NOT_RECOGNIZED",
                severity="critical",
                category="Unassigned Teacher",
                message=(
                    f"Row {idx + 1} ({subject or 'Slot'}): Teacher '{teacher_name}' does not match "
                    "any active faculty member in the database."
                ),
                rows=[idx],
            )

        # Room handling: never invent lab rooms; require confirmation if lab room is missing
        if not room and not entry.room_confirmed:
            add_issue(
                missing_information,
                code="MISSING_ROOM",
                severity="missing_info",
                category="Missing Laboratory / Room",
                message=(
                    f"Row {idx + 1} ({canonical_day or 'Slot'} - {subject or 'Slot'}"
                    f"{f' [{batch_norm}]' if batch_norm != 'ALL' else ''}): "
                    "Room/lab location is not specified — enter a room or confirm to proceed."
                ),
                rows=[idx],
            )
            row_has_unconfirmed_info = True

        if row_needs_review:
            review_required_count += 1
            if not is_missing_teacher and (room or entry.room_confirmed):
                add_issue(
                    missing_information,
                    code="NEEDS_MANUAL_REVIEW",
                    severity="missing_info",
                    category="Manual Review Required",
                    message=f"Row {idx + 1}: {row_review_reason or 'Flagged for manual review.'}",
                    rows=[idx],
                )
        elif row_has_unconfirmed_info:
            review_required_count += 1
        else:
            successfully_extracted_count += 1

        # Individual named instructor tokens for conflict checking
        individual_instructors = [
            _strip_teacher_titles(part)
            for part in _split_staff_names(teacher_name)
            if _normalize_text(part) not in NON_INDIVIDUAL_STAFF_LABELS
            and _strip_teacher_titles(part)
        ]

        # Cross-section teacher & confirmed-room conflicts
        if canonical_day and valid_time_range and start_min is not None and end_min is not None:
            for other_entry, other_tt in other_entries:
                if _normalize_text(other_entry.day_of_week) != _normalize_text(canonical_day):
                    continue
                o_start, _ = _parse_time_to_minutes(other_entry.start_time)
                o_end, _ = _parse_time_to_minutes(other_entry.end_time)
                if o_start is None or o_end is None or not _intervals_overlap(start_min, end_min, o_start, o_end):
                    continue

                other_scope = f"{other_tt.academic_class.name} ({other_tt.section.name})"
                other_instructors = {
                    _strip_teacher_titles(part)
                    for part in _split_staff_names(other_entry.teacher_name)
                    if _normalize_text(part) not in NON_INDIVIDUAL_STAFF_LABELS
                    and _strip_teacher_titles(part)
                }

                if (
                    (matched_teacher_id is not None and other_entry.teacher_id == matched_teacher_id)
                    or (set(individual_instructors) & other_instructors)
                ):
                    add_issue(
                        critical_conflicts,
                        code="CROSS_SECTION_TEACHER_CONFLICT",
                        severity="critical",
                        category="Teacher Scheduling Conflict",
                        message=(
                            f"Row {idx + 1}: {teacher_name} is already scheduled in {other_scope} "
                            f"on {canonical_day} ({other_entry.start_time}–{other_entry.end_time})."
                        ),
                        rows=[idx],
                    )

                if (
                    room
                    and entry.room_confirmed
                    and other_entry.room
                    and other_entry.room_confirmed
                    and _normalize_text(other_entry.room) == _normalize_text(room)
                ):
                    add_issue(
                        critical_conflicts,
                        code="CROSS_SECTION_ROOM_CONFLICT",
                        severity="critical",
                        category="Room Scheduling Conflict",
                        message=(
                            f"Row {idx + 1}: Room '{room}' is already occupied by {other_scope} "
                            f"on {canonical_day} ({other_entry.start_time}–{other_entry.end_time})."
                        ),
                        rows=[idx],
                    )

        resolved_entries_data.append(
            {
                "subject": subject,
                "subject_code": subject_code,
                "teacher_name": teacher_name,
                "teacher_id": matched_teacher_id,
                "batch": None if batch_norm == "ALL" else batch_norm,
                "room": room or None,
                "activity_type": activity_type,
                "room_confirmed": entry.room_confirmed or bool(room),
                "needs_manual_review": row_needs_review,
                "review_reason": row_review_reason,
                "canonical_day": canonical_day or raw_day,
                "norm_start": norm_start or (entry.start_time or "").strip(),
                "norm_end": norm_end or (entry.end_time or "").strip(),
            }
        )

        normalized_rows.append(
            {
                "idx": idx,
                "day": canonical_day or raw_day,
                "period": entry.period_number,
                "start_min": start_min,
                "end_min": end_min,
                "norm_start": norm_start,
                "norm_end": norm_end,
                "valid_time": valid_time_range,
                "subject": subject,
                "teacher_name": teacher_name,
                "teacher_id": matched_teacher_id,
                "instructors": set(individual_instructors),
                "batch": batch_norm,
                "room": room,
                "room_confirmed": entry.room_confirmed or bool(room),
            }
        )

    # Intra-timetable batch-aware pairwise checks
    seen_duplicates: set[Tuple[int, int]] = set()
    for i in range(len(normalized_rows)):
        a = normalized_rows[i]
        for j in range(i + 1, len(normalized_rows)):
            b = normalized_rows[j]
            if not a["day"] or not b["day"] or _normalize_text(a["day"]) != _normalize_text(b["day"]):
                continue

            same_batch_scope = a["batch"] == b["batch"]
            same_times = a["norm_start"] and a["norm_start"] == b["norm_start"] and a["norm_end"] == b["norm_end"]
            same_period = a["period"] is not None and a["period"] == b["period"]

            # 1. Exact duplicate entry
            if (
                same_batch_scope
                and (same_times or same_period)
                and a["subject"]
                and _normalize_text(a["subject"]) == _normalize_text(b["subject"])
                and _strip_teacher_titles(a["teacher_name"]) == _strip_teacher_titles(b["teacher_name"])
            ):
                pair = (i, j)
                if pair not in seen_duplicates:
                    seen_duplicates.add(pair)
                    batch_tag = f" [{a['batch']}]" if a["batch"] != "ALL" else ""
                    add_issue(
                        critical_conflicts,
                        code="DUPLICATE_ENTRY",
                        severity="critical",
                        category="Duplicate Entry",
                        message=f"Rows {i + 1} & {j + 1}: Duplicate entry for {a['day']} ({a['subject']}{batch_tag}).",
                        rows=[i, j],
                    )
                continue

            overlaps_by_time = (
                a["valid_time"]
                and b["valid_time"]
                and a["start_min"] is not None
                and b["start_min"] is not None
                and _intervals_overlap(a["start_min"], a["end_min"], b["start_min"], b["end_min"])
            )
            if not overlaps_by_time:
                continue

            detail_reason = f"{a['norm_start']}–{a['norm_end']} overlaps {b['norm_start']}–{b['norm_end']}"

            # 2. Class / Batch scheduling conflict (different batches running parallel labs do NOT conflict!)
            if a["batch"] == "ALL" or b["batch"] == "ALL":
                add_issue(
                    critical_conflicts,
                    code="CLASS_PERIOD_OVERLAP",
                    severity="critical",
                    category="Overlapping Periods / Class Conflict",
                    message=(
                        f"Rows {i + 1} & {j + 1} ({a['day']}): Class schedule overlap ({detail_reason})."
                    ),
                    rows=[i, j],
                )
            elif a["batch"] == b["batch"]:
                add_issue(
                    critical_conflicts,
                    code="BATCH_SCHEDULE_CONFLICT",
                    severity="critical",
                    category="Batch Scheduling Conflict",
                    message=(
                        f"Rows {i + 1} & {j + 1} ({a['day']}): Batch {a['batch']} is scheduled "
                        f"for multiple simultaneous activities ({detail_reason})."
                    ),
                    rows=[i, j],
                )

            # 3. Genuine Teacher scheduling conflict (even across different batches!)
            shared_instructors = a["instructors"] & b["instructors"]
            same_db_teacher = a["teacher_id"] is not None and a["teacher_id"] == b["teacher_id"]
            if same_db_teacher or shared_instructors:
                add_issue(
                    critical_conflicts,
                    code="TEACHER_OVERLAP",
                    severity="critical",
                    category="Teacher Scheduling Conflict",
                    message=(
                        f"Rows {i + 1} & {j + 1} ({a['day']}): Teacher '{a['teacher_name']}' "
                        f"is double-booked ({detail_reason})."
                    ),
                    rows=[i, j],
                )

            # 4. Genuine Room scheduling conflict (only when BOTH slots have confirmed explicit rooms)
            if (
                a["room"]
                and b["room"]
                and a["room_confirmed"]
                and b["room_confirmed"]
                and _normalize_text(a["room"]) == _normalize_text(b["room"])
            ):
                add_issue(
                    critical_conflicts,
                    code="ROOM_OVERLAP",
                    severity="critical",
                    category="Room Scheduling Conflict",
                    message=(
                        f"Rows {i + 1} & {j + 1} ({a['day']}): Room '{a['room']}' "
                        f"is double-booked ({detail_reason})."
                    ),
                    rows=[i, j],
                )

    if critical_conflicts:
        final_status = "blocked"
        can_publish = False
        summary = (
            f"Blocked: {len(critical_conflicts)} critical scheduling conflict(s) or error(s) "
            "must be resolved before this timetable can be verified or published."
        )
    elif review_required_count > 0 or missing_information:
        final_status = "needs_correction"
        can_publish = False
        summary = (
            f"Needs correction: {len(missing_information)} missing or uncertain item(s) "
            "(such as unconfirmed lab rooms or non-teaching activity instructors) require HOD confirmation."
        )
    else:
        final_status = "verified"
        can_publish = True
        summary = (
            f"Verified: All {len(entries)} timetable entries (including batch-wise rotations) "
            "passed deterministic validation with zero scheduling conflicts."
        )

    validated_entries: list[TimetableEntryOut] = []
    for idx, entry in enumerate(entries):
        res = resolved_entries_data[idx]
        validated_entries.append(
            TimetableEntryOut(
                sort_order=idx,
                day_of_week=res["canonical_day"],
                period_number=entry.period_number,
                period_range=entry.period_range or (str(entry.period_number) if entry.period_number else None),
                start_time=res["norm_start"],
                end_time=res["norm_end"],
                subject_name=res["subject"],
                subject_code=res["subject_code"],
                teacher_name=res["teacher_name"],
                teacher_id=res["teacher_id"],
                batch=res["batch"],
                room=res["room"],
                session_group=entry.session_group,
                activity_type=res["activity_type"],
                room_confirmed=res["room_confirmed"],
                notes=entry.notes.strip() if entry.notes else None,
                confidence_status="uncertain" if res["needs_manual_review"] else entry.confidence_status,
                needs_manual_review=res["needs_manual_review"],
                review_reason=res["review_reason"],
                row_issues=row_issues.get(idx, []),
            )
        )

    report = VerificationReportOut(
        total_entries=len(entries),
        successfully_extracted_entries=successfully_extracted_count,
        entries_requiring_review=review_required_count,
        critical_conflicts=critical_conflicts,
        warnings=warnings,
        missing_information=missing_information,
        verification_status=final_status,  # type: ignore[arg-type]
        can_publish=can_publish,
        summary=summary,
        checked_at=datetime.now(timezone.utc),
    )

    return validated_entries, report, resolved_mappings
