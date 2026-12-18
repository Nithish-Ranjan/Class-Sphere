"""Faculty Class Log service aggregating real HOD timetable, AttendanceSession, and audited notes."""

from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.attendance import AttendanceSession
from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.faculty_features import ClassLogNote
from app.models.timetable import TimetableEntry, TimetableVersion
from app.models.user import User
from app.schemas.class_log import (
    ClassLogEntryOut,
    ClassLogListResponse,
    ClassLogNoteCreateRequest,
    ClassLogNoteOut,
    ClassLogNoteUpdateRequest,
)
from app.services.activity_service import record_activity
from app.services.faculty_portal_service import _entry_belongs_to_teacher


def _serialize_note(note: ClassLogNote) -> ClassLogNoteOut:
    return ClassLogNoteOut(
        id=note.id,
        attendance_session_id=note.attendance_session_id,
        timetable_entry_id=note.timetable_entry_id,
        class_id=note.class_id,
        section_id=note.section_id,
        subject_name=note.subject_name,
        log_date=note.log_date,
        note_text=note.note_text,
        created_by_name=note.created_by.full_name,
        updated_by_name=note.updated_by.full_name,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def _format_scheduled_info(entry: TimetableEntry | None) -> Optional[str]:
    if not entry:
        return None
    parts = [entry.day_of_week, f"{entry.start_time}–{entry.end_time}"]
    if entry.period_range:
        parts.append(f"Periods {entry.period_range}")
    elif entry.period_number:
        parts.append(f"Period {entry.period_number}")
    if entry.room:
        parts.append(f"Room {entry.room}")
    return " • ".join(parts)


def list_class_logs(
    db: Session,
    *,
    teacher: TeacherProfile,
    class_id: Optional[int] = None,
    section_id: Optional[int] = None,
    session_status: Optional[str] = None,
) -> ClassLogListResponse:
    """Return real conducted sessions, live attendance counts, scheduled details, and audited faculty notes."""
    sess_stmt = (
        select(AttendanceSession)
        .options(
            joinedload(AttendanceSession.faculty),
            joinedload(AttendanceSession.academic_class),
            joinedload(AttendanceSession.section),
            joinedload(AttendanceSession.timetable_entry),
            joinedload(AttendanceSession.records),
        )
        .where(AttendanceSession.faculty_id == teacher.id)
        .order_by(AttendanceSession.session_date.desc(), AttendanceSession.started_at.desc())
    )
    if class_id is not None:
        sess_stmt = sess_stmt.where(AttendanceSession.class_id == class_id)
    if section_id is not None:
        sess_stmt = sess_stmt.where(AttendanceSession.section_id == section_id)

    sessions = list(db.execute(sess_stmt).unique().scalars().all())

    notes_stmt = (
        select(ClassLogNote)
        .options(
            joinedload(ClassLogNote.academic_class),
            joinedload(ClassLogNote.section),
            joinedload(ClassLogNote.timetable_entry),
            joinedload(ClassLogNote.created_by),
            joinedload(ClassLogNote.updated_by),
        )
        .where(ClassLogNote.faculty_id == teacher.id)
        .order_by(ClassLogNote.created_at.asc())
    )
    if class_id is not None:
        notes_stmt = notes_stmt.where(ClassLogNote.class_id == class_id)
    if section_id is not None:
        notes_stmt = notes_stmt.where(ClassLogNote.section_id == section_id)

    all_notes = list(db.execute(notes_stmt).scalars().all())
    notes_by_session: dict[int, list[ClassLogNoteOut]] = {}
    standalone_notes: list[ClassLogNote] = []
    for n in all_notes:
        if n.attendance_session_id is not None:
            notes_by_session.setdefault(n.attendance_session_id, []).append(_serialize_note(n))
        else:
            standalone_notes.append(n)

    entries: list[ClassLogEntryOut] = []
    for s in sessions:
        recs = s.records
        present_cnt = sum(1 for r in recs if r.final_status == "present")
        absent_cnt = sum(1 for r in recs if r.final_status == "absent")
        review_cnt = sum(1 for r in recs if r.final_status == "not_sure")
        pending_cnt = sum(1 for r in recs if r.final_status == "pending")

        if s.status == "open":
            computed_status = "open"
        elif review_cnt > 0 or pending_cnt > 0:
            computed_status = "pending_review"
        else:
            computed_status = "completed"

        entries.append(
            ClassLogEntryOut(
                log_key=f"session:{s.id}",
                log_date=s.session_date,
                subject_name=s.subject_name,
                subject_code=s.subject_code,
                class_id=s.class_id,
                class_name=s.academic_class.name,
                class_code=s.academic_class.code,
                section_id=s.section_id,
                section_name=s.section.name,
                batch=s.batch,
                faculty_name=s.faculty.full_name,
                scheduled_info=_format_scheduled_info(s.timetable_entry),
                attendance_session_id=s.id,
                session_status=computed_status,
                total_students=len(recs),
                present_count=present_cnt,
                absent_count=absent_cnt,
                manual_review_count=review_cnt,
                pending_count=pending_cnt,
                notes=notes_by_session.get(s.id, []),
            )
        )

    # Group standalone notes by (log_date, class_id, section_id, subject_name)
    standalone_groups: dict[tuple[date, int, int, str], list[ClassLogNote]] = {}
    for n in standalone_notes:
        key = (n.log_date, n.class_id, n.section_id, n.subject_name)
        standalone_groups.setdefault(key, []).append(n)

    for (l_date, cid, sid, subj), group in standalone_groups.items():
        first = group[0]
        entries.append(
            ClassLogEntryOut(
                log_key=f"note:{l_date.isoformat()}:{cid}:{sid}:{subj}",
                log_date=l_date,
                subject_name=subj,
                subject_code=None,
                class_id=cid,
                class_name=first.academic_class.name,
                class_code=first.academic_class.code,
                section_id=sid,
                section_name=first.section.name,
                batch=first.timetable_entry.batch if first.timetable_entry else None,
                faculty_name=teacher.full_name,
                scheduled_info=_format_scheduled_info(first.timetable_entry),
                attendance_session_id=None,
                session_status="note_only",
                total_students=0,
                present_count=0,
                absent_count=0,
                manual_review_count=0,
                pending_count=0,
                notes=[_serialize_note(n) for n in group],
            )
        )

    if session_status and session_status.strip():
        entries = [e for e in entries if e.session_status == session_status.strip()]

    entries.sort(key=lambda e: (e.log_date, e.attendance_session_id or 0), reverse=True)
    return ClassLogListResponse(items=entries, total=len(entries))


def create_class_log_note(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    payload: ClassLogNoteCreateRequest,
) -> ClassLogNoteOut:
    """Create a class log note linked to an owned attendance session, timetable slot, or assignment."""
    cleaned = payload.note_text.strip()
    if len(cleaned) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Note text cannot be blank.")

    attendance_session_id: Optional[int] = None
    timetable_entry_id: Optional[int] = None

    if payload.attendance_session_id is not None:
        session = db.get(AttendanceSession, payload.attendance_session_id)
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found.")
        if session.faculty_id != teacher.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You may only add notes to your own attendance sessions.",
            )
        attendance_session_id = session.id
        timetable_entry_id = session.timetable_entry_id
        class_id = session.class_id
        section_id = session.section_id
        subject_name = session.subject_name
        log_date = payload.log_date or session.session_date
    elif payload.timetable_entry_id is not None:
        entry = (
            db.execute(
                select(TimetableEntry)
                .options(joinedload(TimetableEntry.timetable_version).joinedload(TimetableVersion.timetable))
                .where(TimetableEntry.id == payload.timetable_entry_id)
            )
            .scalar_one_or_none()
        )
        if not entry or not entry.timetable_version:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable slot not found.")
        if not _entry_belongs_to_teacher(entry, teacher):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to this timetable slot.",
            )
        tt = entry.timetable_version.timetable
        timetable_entry_id = entry.id
        class_id = tt.class_id
        section_id = tt.section_id
        subject_name = entry.subject_name
        log_date = payload.log_date or date.today()
    elif payload.assignment_id is not None:
        assign = db.get(TeacherAssignment, payload.assignment_id)
        if not assign:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
        if assign.teacher_id != teacher.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You may only add class notes for your own assigned classes.",
            )
        class_id = assign.class_id
        section_id = assign.section_id
        subject_name = assign.subject_name
        log_date = payload.log_date or date.today()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select an attendance session, timetable slot, or assignment for this class note.",
        )

    note = ClassLogNote(
        faculty_id=teacher.id,
        attendance_session_id=attendance_session_id,
        timetable_entry_id=timetable_entry_id,
        class_id=class_id,
        section_id=section_id,
        subject_name=subject_name,
        log_date=log_date,
        note_text=cleaned,
        created_by_user_id=actor_user.id,
        updated_by_user_id=actor_user.id,
    )
    db.add(note)
    db.flush()

    record_activity(
        db,
        actor_id=actor_user.id,
        action="class_log_note_created",
        entity_type="class_log_note",
        entity_id=note.id,
        summary=f"{teacher.full_name} added class note for {subject_name} ({log_date}).",
    )
    db.commit()

    loaded = (
        db.execute(
            select(ClassLogNote)
            .options(joinedload(ClassLogNote.created_by), joinedload(ClassLogNote.updated_by))
            .where(ClassLogNote.id == note.id)
        )
        .scalar_one()
    )
    return _serialize_note(loaded)


def update_class_log_note(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    note_id: int,
    payload: ClassLogNoteUpdateRequest,
) -> ClassLogNoteOut:
    """Update an existing faculty class note, verifying ownership and updating modified audit fields."""
    note = db.get(ClassLogNote, note_id)
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class log note not found.")
    if note.faculty_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only modify your own class log notes.",
        )

    cleaned = payload.note_text.strip()
    if len(cleaned) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Note text cannot be blank.")

    note.note_text = cleaned
    note.updated_by_user_id = actor_user.id

    record_activity(
        db,
        actor_id=actor_user.id,
        action="class_log_note_updated",
        entity_type="class_log_note",
        entity_id=note.id,
        summary=f"{teacher.full_name} updated class note #{note.id} ({note.subject_name}).",
    )
    db.commit()
    db.expire(note)

    loaded = (
        db.execute(
            select(ClassLogNote)
            .options(joinedload(ClassLogNote.created_by), joinedload(ClassLogNote.updated_by))
            .where(ClassLogNote.id == note.id)
        )
        .scalar_one()
    )
    return _serialize_note(loaded)
