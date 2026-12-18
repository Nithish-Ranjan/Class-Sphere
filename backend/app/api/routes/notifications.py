"""In-app website notifications endpoints with strict recipient-level authorization."""

from fastapi import APIRouter, Depends, Path as ApiPath, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context
from app.core.database import get_db
from app.schemas.notifications_sos import NotificationListResponse, NotificationOut
from app.services.notifications_service import (
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["In-App Notifications"])


@router.get("", response_model=NotificationListResponse)
def get_my_notifications(
    unread_only: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    """Return persisted in-app notifications belonging exclusively to the authenticated user."""
    return list_user_notifications(db, user=auth.user, unread_only=unread_only)


@router.post("/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: int = ApiPath(..., gt=0),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> NotificationOut:
    """Mark a single notification addressed to the caller as read."""
    return mark_notification_read(db, user=auth.user, notification_id=notification_id)


@router.post("/read-all")
def read_all_notifications(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Mark all unread notifications addressed to the caller as read."""
    updated = mark_all_notifications_read(db, user=auth.user)
    return {"marked_read": updated}
