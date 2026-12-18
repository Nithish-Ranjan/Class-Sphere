"""Student SOS, Faculty SOS, incident management, and authorised emergency contacts service."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.faculty import TeacherAssignment, TeacherProfile
from app.models.notifications_sos import EmergencyContact, Notification, SosIncident
from app.models.student import StudentProfile
from app.models.user import User, UserRole
from app.schemas.notifications_sos import (
    EmergencyContactCandidateOut,
    EmergencyContactCreateRequest,
    EmergencyContactOut,
    FacultySosCreateRequest,
    SosIncidentOut,
    SosListResponse,
    StudentSosCreateRequest,
)
from app.services.activity_service import record_activity
from app.services.notifications_service import create_in_app_notifications


def _serialize_contact(c: EmergencyContact) -> EmergencyContactOut:
    return EmergencyContactOut(
        id=c.id,
        department_id=c.department_id,
        department_name=c.department.name,
        user_id=c.user_id,
        full_name=c.user.full_name,
        email=c.user.email,
        user_role=c.user.role.value,
        role_label=c.role_label,
        is_active=c.is_active,
        created_at=c.created_at,
    )


def _serialize_incident(inc: SosIncident, viewer: User) -> SosIncidentOut:
    recipients = list(inc.recipient_user_ids or [])
    can_manage = (
        viewer.role in (UserRole.HOD, UserRole.TEACHER)
        and viewer.id in recipients
    )
    return SosIncidentOut(
        id=inc.id,
        sender_user_id=inc.sender_user_id,
        sender_name=inc.sender.full_name,
        sender_role=inc.sender_role,
        student_id=inc.student_id,
        student_code=inc.student.student_code if inc.student else None,
        faculty_id=inc.faculty_id,
        teacher_code=inc.faculty.teacher_code if inc.faculty else None,
        department_id=inc.department_id,
        department_name=inc.department.name,
        class_id=inc.class_id,
        class_name=inc.academic_class.name if inc.academic_class else None,
        section_id=inc.section_id,
        section_name=inc.section.name if inc.section else None,
        assigned_faculty_name=inc.assigned_faculty.full_name if inc.assigned_faculty else None,
        emergency_category=inc.emergency_category,
        description=inc.description,
        status=inc.status,
        recipient_count=len(recipients),
        can_manage=can_manage,
        acknowledged_by_name=inc.acknowledged_by.full_name if inc.acknowledged_by else None,
        acknowledged_at=inc.acknowledged_at,
        resolved_by_name=inc.resolved_by.full_name if inc.resolved_by else None,
        resolved_at=inc.resolved_at,
        resolution_details=inc.resolution_details,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
    )


def _load_incident_full(db: Session, incident_id: int) -> SosIncident:
    row = (
        db.execute(
            select(SosIncident)
            .options(
                joinedload(SosIncident.sender),
                joinedload(SosIncident.student),
                joinedload(SosIncident.faculty),
                joinedload(SosIncident.assigned_faculty),
                joinedload(SosIncident.department),
                joinedload(SosIncident.academic_class),
                joinedload(SosIncident.section),
                joinedload(SosIncident.acknowledged_by),
                joinedload(SosIncident.resolved_by),
            )
            .where(SosIncident.id == incident_id)
        )
        .scalar_one_or_none()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOS incident not found.")
    return row


def _department_hod_user_ids(db: Session, department_id: int) -> list[int]:
    rows = db.execute(
        select(User.id).where(
            User.role == UserRole.HOD,
            User.is_active.is_(True),
            (User.department_id == department_id) | (User.department_id.is_(None)),
        )
    ).scalars().all()
    return [int(uid) for uid in rows]


def _department_emergency_contact_user_ids(db: Session, department_id: int) -> list[int]:
    rows = (
        db.execute(
            select(EmergencyContact.user_id)
            .join(User, EmergencyContact.user_id == User.id)
            .where(
                EmergencyContact.department_id == department_id,
                EmergencyContact.is_active.is_(True),
                User.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    return [int(uid) for uid in rows]


def list_emergency_contacts(db: Session, department_id: Optional[int]) -> list[EmergencyContactOut]:
    stmt = (
        select(EmergencyContact)
        .options(joinedload(EmergencyContact.department), joinedload(EmergencyContact.user))
        .where(EmergencyContact.is_active.is_(True))
        .order_by(EmergencyContact.created_at.asc())
    )
    if department_id is not None:
        stmt = stmt.where(EmergencyContact.department_id == department_id)
    rows = list(db.execute(stmt).scalars().all())
    return [_serialize_contact(c) for c in rows]


def list_emergency_contact_candidates(db: Session, hod_user: User) -> list[EmergencyContactCandidateOut]:
    """List active HOD/TEACHER system accounts eligible to be designated as emergency recipients."""
    stmt = (
        select(User)
        .where(
            User.is_active.is_(True),
            User.role.in_([UserRole.HOD, UserRole.TEACHER]),
        )
        .order_by(User.full_name.asc())
    )
    if hod_user.department_id is not None:
        stmt = stmt.where((User.department_id == hod_user.department_id) | (User.department_id.is_(None)))
    users = list(db.execute(stmt).scalars().all())
    return [
        EmergencyContactCandidateOut(
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            role=u.role.value,
        )
        for u in users
    ]


def add_emergency_contact(
    db: Session,
    *,
    hod_user: User,
    payload: EmergencyContactCreateRequest,
) -> EmergencyContactOut:
    """Designate an authorised HOD/Faculty account as an emergency SOS recipient (HOD only)."""
    target_user = db.get(User, payload.user_id)
    if not target_user or not target_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected user account does not exist or is inactive.",
        )
    if target_user.role not in (UserRole.HOD, UserRole.TEACHER):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only authorised HOD or Faculty system accounts can be configured as emergency contacts.",
        )

    dept_id = hod_user.department_id or target_user.department_id
    if dept_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department association is required to configure an emergency contact.",
        )

    existing = (
        db.execute(
            select(EmergencyContact).where(
                EmergencyContact.department_id == dept_id,
                EmergencyContact.user_id == target_user.id,
            )
        )
        .scalar_one_or_none()
    )
    if existing:
        if not existing.is_active:
            existing.is_active = True
            existing.role_label = payload.role_label.strip()
            db.commit()
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{target_user.full_name} is already configured as an emergency contact.",
            )
    else:
        existing = EmergencyContact(
            department_id=dept_id,
            user_id=target_user.id,
            role_label=payload.role_label.strip(),
            is_active=True,
            added_by_user_id=hod_user.id,
        )
        db.add(existing)
        record_activity(
            db,
            actor_id=hod_user.id,
            action="emergency_contact_added",
            entity_type="emergency_contact",
            entity_id=target_user.id,
            summary=f"Designated {target_user.full_name} ({payload.role_label.strip()}) as emergency SOS contact.",
        )
        db.commit()

    loaded = (
        db.execute(
            select(EmergencyContact)
            .options(joinedload(EmergencyContact.department), joinedload(EmergencyContact.user))
            .where(EmergencyContact.id == existing.id)
        )
        .scalar_one()
    )
    return _serialize_contact(loaded)


def remove_emergency_contact(db: Session, *, hod_user: User, contact_id: int) -> None:
    contact = db.get(EmergencyContact, contact_id)
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")
    if hod_user.department_id is not None and contact.department_id != hod_user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only manage emergency contacts within your assigned department.",
        )
    db.delete(contact)
    db.commit()


def create_student_sos(
    db: Session,
    *,
    student: StudentProfile,
    payload: StudentSosCreateRequest,
) -> SosIncidentOut:
    """Create a persistent Student SOS incident and notify assigned faculty, HOD, and emergency contacts."""
    category = payload.emergency_category.strip()
    description = payload.description.strip() if payload.description and payload.description.strip() else None

    # Resolve assigned faculty teachers for student's class & section (if currently enrolled)
    if student.class_id is not None and student.section_id is not None:
        assigned_rows = list(
            db.execute(
                select(TeacherProfile)
                .join(TeacherAssignment, TeacherAssignment.teacher_id == TeacherProfile.id)
                .where(
                    TeacherAssignment.academic_year_id == student.academic_year_id,
                    TeacherAssignment.class_id == student.class_id,
                    TeacherAssignment.section_id == student.section_id,
                    TeacherProfile.is_active.is_(True),
                )
            )
            .unique()
            .scalars()
            .all()
        )
    else:
        assigned_rows = []
    assigned_faculty = assigned_rows[0] if assigned_rows else None
    faculty_user_ids = [int(t.user_id) for t in assigned_rows if t.user_id is not None]
    hod_ids = _department_hod_user_ids(db, student.department_id)
    ec_ids = _department_emergency_contact_user_ids(db, student.department_id)

    recipient_ids = list(
        dict.fromkeys(uid for uid in [*faculty_user_ids, *hod_ids, *ec_ids] if uid != student.user_id)
    )
    if not recipient_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No authorised HOD or faculty recipient accounts are configured to receive SOS notifications.",
        )

    incident = SosIncident(
        sender_user_id=student.user_id,
        sender_role="student",
        student_id=student.id,
        department_id=student.department_id,
        class_id=student.class_id,
        section_id=student.section_id,
        assigned_faculty_id=assigned_faculty.id if assigned_faculty else None,
        emergency_category=category,
        description=description,
        status="open",
        recipient_user_ids=recipient_ids,
    )
    db.add(incident)
    db.flush()

    desc_snippet = f" — {description}" if description else ""
    scope_label = (
        f"{student.academic_class.name} ({student.section.name})"
        if student.academic_class and student.section
        else "Department Cohort"
    )
    create_in_app_notifications(
        db,
        recipient_user_ids=recipient_ids,
        sender_user_id=student.user_id,
        notification_type="student_sos",
        title=f"Student SOS: {category}",
        message=(
            f"{student.user.full_name} ({student.student_code}) in "
            f"{scope_label} raised an SOS alert{desc_snippet}."
        ),
        related_entity_type="sos_incident",
        related_incident_id=incident.id,
        acknowledgement_status="open",
    )

    record_activity(
        db,
        actor_id=student.user_id,
        action="student_sos_submitted",
        entity_type="sos_incident",
        entity_id=incident.id,
        summary=f"Student {student.student_code} submitted SOS ({category}) to {len(recipient_ids)} recipient(s).",
    )
    db.commit()
    return _serialize_incident(_load_incident_full(db, incident.id), student.user)


def create_faculty_sos(
    db: Session,
    *,
    teacher: TeacherProfile,
    actor_user: User,
    payload: FacultySosCreateRequest,
) -> SosIncidentOut:
    """Create a persistent Faculty SOS incident and notify HOD + authorised emergency contacts."""
    category = payload.emergency_category.strip()
    description = payload.description.strip() if payload.description and payload.description.strip() else None

    hod_ids = _department_hod_user_ids(db, teacher.department_id)
    ec_ids = _department_emergency_contact_user_ids(db, teacher.department_id)
    recipient_ids = list(dict.fromkeys(uid for uid in [*hod_ids, *ec_ids] if uid != actor_user.id))

    if not recipient_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No authorised HOD or emergency contact recipient accounts exist for this department.",
        )

    incident = SosIncident(
        sender_user_id=actor_user.id,
        sender_role="teacher",
        faculty_id=teacher.id,
        department_id=teacher.department_id,
        emergency_category=category,
        description=description,
        status="open",
        recipient_user_ids=recipient_ids,
    )
    db.add(incident)
    db.flush()

    desc_snippet = f" — {description}" if description else ""
    create_in_app_notifications(
        db,
        recipient_user_ids=recipient_ids,
        sender_user_id=actor_user.id,
        notification_type="faculty_sos",
        title=f"Faculty SOS: {category}",
        message=f"{teacher.full_name} ({teacher.teacher_code}) raised a Faculty SOS alert{desc_snippet}.",
        related_entity_type="sos_incident",
        related_incident_id=incident.id,
        acknowledgement_status="open",
    )

    record_activity(
        db,
        actor_id=actor_user.id,
        action="faculty_sos_submitted",
        entity_type="sos_incident",
        entity_id=incident.id,
        summary=f"Faculty {teacher.teacher_code} submitted SOS ({category}) to {len(recipient_ids)} recipient(s).",
    )
    db.commit()
    return _serialize_incident(_load_incident_full(db, incident.id), actor_user)


def list_sos_incidents_for_user(db: Session, *, user: User) -> SosListResponse:
    """Return ONLY SOS incidents sent by this user or explicitly addressed to this user."""
    all_rows = list(
        db.execute(
            select(SosIncident)
            .options(
                joinedload(SosIncident.sender),
                joinedload(SosIncident.student),
                joinedload(SosIncident.faculty),
                joinedload(SosIncident.assigned_faculty),
                joinedload(SosIncident.department),
                joinedload(SosIncident.academic_class),
                joinedload(SosIncident.section),
                joinedload(SosIncident.acknowledged_by),
                joinedload(SosIncident.resolved_by),
            )
            .order_by(SosIncident.created_at.desc(), SosIncident.id.desc())
        )
        .scalars()
        .all()
    )
    visible = [
        r for r in all_rows if r.sender_user_id == user.id or user.id in (r.recipient_user_ids or [])
    ]
    unresolved = sum(1 for r in visible if r.status != "resolved" and user.id in (r.recipient_user_ids or []))
    return SosListResponse(
        items=[_serialize_incident(r, user) for r in visible],
        total=len(visible),
        unresolved_count=unresolved,
    )


def get_sos_incident_for_user(db: Session, *, user: User, incident_id: int) -> SosIncidentOut:
    inc = _load_incident_full(db, incident_id)
    if inc.sender_user_id != user.id and user.id not in (inc.recipient_user_ids or []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this SOS incident.",
        )
    return _serialize_incident(inc, user)


def _sync_incident_notification_status(db: Session, incident_id: int, new_status: str) -> None:
    linked = list(
        db.execute(
            select(Notification).where(Notification.related_incident_id == incident_id)
        )
        .scalars()
        .all()
    )
    for n in linked:
        n.acknowledgement_status = new_status


def acknowledge_sos_incident(db: Session, *, user: User, incident_id: int) -> SosIncidentOut:
    """Allow an authorised HOD/Faculty recipient to acknowledge an Open SOS incident."""
    if user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot acknowledge SOS incidents.",
        )
    inc = _load_incident_full(db, incident_id)
    if user.id not in (inc.recipient_user_ids or []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a designated recipient of this SOS incident.",
        )
    if inc.status == "resolved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot acknowledge an incident that has already been resolved.",
        )

    now_utc = datetime.now(timezone.utc)
    if inc.status == "open":
        inc.status = "acknowledged"
        inc.acknowledged_by_user_id = user.id
        inc.acknowledged_at = now_utc
        _sync_incident_notification_status(db, inc.id, "acknowledged")

        create_in_app_notifications(
            db,
            recipient_user_ids=[inc.sender_user_id],
            sender_user_id=user.id,
            notification_type="sos_update",
            title=f"SOS Acknowledged (#{inc.id})",
            message=f"{user.full_name} acknowledged your {inc.emergency_category} SOS incident.",
            related_entity_type="sos_incident",
            related_incident_id=inc.id,
            acknowledgement_status="acknowledged",
        )
        record_activity(
            db,
            actor_id=user.id,
            action="sos_acknowledged",
            entity_type="sos_incident",
            entity_id=inc.id,
            summary=f"{user.full_name} acknowledged SOS incident #{inc.id}.",
        )
        db.commit()
        db.expire(inc)

    return _serialize_incident(_load_incident_full(db, inc.id), user)


def resolve_sos_incident(
    db: Session,
    *,
    user: User,
    incident_id: int,
    resolution_details: str,
) -> SosIncidentOut:
    """Allow an authorised HOD/Faculty recipient to resolve an SOS incident with resolution notes."""
    if user.role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot resolve SOS incidents.",
        )
    inc = _load_incident_full(db, incident_id)
    if user.id not in (inc.recipient_user_ids or []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a designated recipient of this SOS incident.",
        )
    cleaned = resolution_details.strip()
    if len(cleaned) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide meaningful resolution notes.",
        )

    now_utc = datetime.now(timezone.utc)
    if inc.acknowledged_by_user_id is None:
        inc.acknowledged_by_user_id = user.id
        inc.acknowledged_at = now_utc

    inc.status = "resolved"
    inc.resolved_by_user_id = user.id
    inc.resolved_at = now_utc
    inc.resolution_details = cleaned
    _sync_incident_notification_status(db, inc.id, "resolved")

    create_in_app_notifications(
        db,
        recipient_user_ids=[inc.sender_user_id],
        sender_user_id=user.id,
        notification_type="sos_update",
        title=f"SOS Resolved (#{inc.id})",
        message=f"{user.full_name} resolved your {inc.emergency_category} SOS: {cleaned}",
        related_entity_type="sos_incident",
        related_incident_id=inc.id,
        acknowledgement_status="resolved",
    )
    record_activity(
        db,
        actor_id=user.id,
        action="sos_resolved",
        entity_type="sos_incident",
        entity_id=inc.id,
        summary=f"{user.full_name} resolved SOS incident #{inc.id}: {cleaned}",
    )
    db.commit()
    db.expire(inc)
    return _serialize_incident(_load_incident_full(db, inc.id), user)
