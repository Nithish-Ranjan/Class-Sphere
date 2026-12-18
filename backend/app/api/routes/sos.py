"""Student SOS, Faculty SOS, incident management, and emergency contacts API routes."""

from fastapi import APIRouter, Depends, Path as ApiPath, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_hod, require_student, require_teacher
from app.core.database import get_db
from app.models.faculty import TeacherProfile
from app.models.student import StudentProfile
from app.schemas.notifications_sos import (
    EmergencyContactCandidateOut,
    EmergencyContactCreateRequest,
    EmergencyContactOut,
    FacultySosCreateRequest,
    SosIncidentOut,
    SosListResponse,
    SosResolveRequest,
    StudentSosCreateRequest,
)
from app.services.sos_service import (
    acknowledge_sos_incident,
    add_emergency_contact,
    create_faculty_sos,
    create_student_sos,
    get_sos_incident_for_user,
    list_emergency_contact_candidates,
    list_emergency_contacts,
    list_sos_incidents_for_user,
    remove_emergency_contact,
    resolve_sos_incident,
)

router = APIRouter(prefix="/sos", tags=["SOS & Incident Management"])


@router.get("/emergency-contacts", response_model=list[EmergencyContactOut])
def get_emergency_contacts(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[EmergencyContactOut]:
    """Return authorised in-app emergency contacts configured for the caller's department."""
    return list_emergency_contacts(db, auth.user.department_id)


@router.get("/emergency-contacts/candidates", response_model=list[EmergencyContactCandidateOut])
def get_emergency_contact_candidates(
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> list[EmergencyContactCandidateOut]:
    """List authorised HOD/Faculty accounts eligible to receive SOS notifications (HOD only)."""
    return list_emergency_contact_candidates(db, auth.user)


@router.post(
    "/emergency-contacts",
    response_model=EmergencyContactOut,
    status_code=status.HTTP_201_CREATED,
)
def configure_emergency_contact(
    payload: EmergencyContactCreateRequest,
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> EmergencyContactOut:
    """Designate an authorised HOD/Faculty account as a departmental SOS emergency recipient."""
    return add_emergency_contact(db, hod_user=auth.user, payload=payload)


@router.delete("/emergency-contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_emergency_contact(
    contact_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> None:
    """Remove a designated emergency contact (HOD only)."""
    remove_emergency_contact(db, hod_user=auth.user, contact_id=contact_id)


@router.post("/student", response_model=SosIncidentOut, status_code=status.HTTP_201_CREATED)
def submit_student_sos(
    payload: StudentSosCreateRequest,
    student_ctx: tuple[AuthContext, StudentProfile] = Depends(require_student),
    db: Session = Depends(get_db),
) -> SosIncidentOut:
    """Submit a Student SOS and notify assigned faculty, HOD, and emergency contacts in-app."""
    _auth, student = student_ctx
    return create_student_sos(db, student=student, payload=payload)


@router.post("/faculty", response_model=SosIncidentOut, status_code=status.HTTP_201_CREATED)
def submit_faculty_sos(
    payload: FacultySosCreateRequest,
    teacher_ctx: tuple[AuthContext, TeacherProfile] = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SosIncidentOut:
    """Submit a Faculty SOS and notify HOD and authorised emergency contacts in-app."""
    auth, teacher = teacher_ctx
    return create_faculty_sos(db, teacher=teacher, actor_user=auth.user, payload=payload)


@router.get("", response_model=SosListResponse)
def list_sos_incidents(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SosListResponse:
    """Return SOS incidents submitted by or addressed to the authenticated user."""
    return list_sos_incidents_for_user(db, user=auth.user)


@router.get("/{incident_id}", response_model=SosIncidentOut)
def get_sos_incident(
    incident_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SosIncidentOut:
    """Inspect a single SOS incident strictly if sender or designated recipient."""
    return get_sos_incident_for_user(db, user=auth.user, incident_id=incident_id)


@router.post("/{incident_id}/acknowledge", response_model=SosIncidentOut)
def acknowledge_sos(
    incident_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SosIncidentOut:
    """Acknowledge an open SOS incident (authorised HOD/Faculty recipient only)."""
    return acknowledge_sos_incident(db, user=auth.user, incident_id=incident_id)


@router.post("/{incident_id}/resolve", response_model=SosIncidentOut)
def resolve_sos(
    payload: SosResolveRequest,
    incident_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SosIncidentOut:
    """Resolve an SOS incident with resolution notes (authorised HOD/Faculty recipient only)."""
    return resolve_sos_incident(
        db,
        user=auth.user,
        incident_id=incident_id,
        resolution_details=payload.resolution_details,
    )
