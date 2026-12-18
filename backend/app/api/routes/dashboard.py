"""HOD dashboard overview route."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_hod
from app.core.database import get_db
from app.schemas.dashboard import DashboardOverviewResponse
from app.services.dashboard_service import get_dashboard_overview

router = APIRouter(prefix="/dashboard", tags=["HOD Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def dashboard_overview(
    auth: AuthContext = Depends(require_hod),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    """Return live department metrics, timetable publication status, and recent activity."""
    return get_dashboard_overview(db, auth.user)
