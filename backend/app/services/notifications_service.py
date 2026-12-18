"""In-app website notification persistence and strict recipient-scoped access service."""

from datetime import datetime, timezone
from typing import Iterable, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.notifications_sos import Notification
from app.models.user import User
from app.schemas.notifications_sos import NotificationListResponse, NotificationOut


def _serialize_notification(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        recipient_user_id=n.recipient_user_id,
        sender_user_id=n.sender_user_id,
        sender_name=n.sender.full_name if n.sender else None,
        notification_type=n.notification_type,
        title=n.title,
        message=n.message,
        related_entity_type=n.related_entity_type,
        related_incident_id=n.related_incident_id,
        related_record_id=n.related_record_id,
        is_read=n.is_read,
        read_at=n.read_at,
        acknowledgement_status=n.acknowledgement_status,
        created_at=n.created_at,
    )


def create_in_app_notifications(
    db: Session,
    *,
    recipient_user_ids: Iterable[int],
    sender_user_id: Optional[int],
    notification_type: str,
    title: str,
    message: str,
    related_entity_type: Optional[str] = None,
    related_incident_id: Optional[int] = None,
    related_record_id: Optional[int] = None,
    acknowledgement_status: Optional[str] = None,
) -> list[Notification]:
    """
    Create persistent PostgreSQL in-app notification rows for deduplicated valid recipients.
    Caller controls transaction commit so notification creation is atomic with the triggering event.
    """
    unique_ids = list(dict.fromkeys(uid for uid in recipient_user_ids if uid))
    created: list[Notification] = []
    for uid in unique_ids:
        row = Notification(
            recipient_user_id=uid,
            sender_user_id=sender_user_id,
            notification_type=notification_type,
            title=title[:160],
            message=message,
            related_entity_type=related_entity_type,
            related_incident_id=related_incident_id,
            related_record_id=related_record_id,
            acknowledgement_status=acknowledgement_status,
            is_read=False,
        )
        db.add(row)
        created.append(row)
    return created


def list_user_notifications(
    db: Session,
    *,
    user: User,
    unread_only: bool = False,
) -> NotificationListResponse:
    """Return ONLY notifications addressed to the authenticated user."""
    stmt = (
        select(Notification)
        .options(joinedload(Notification.sender))
        .where(Notification.recipient_user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    rows = list(db.execute(stmt).scalars().all())
    unread_count = sum(1 for r in rows if not r.is_read)
    filtered = [r for r in rows if not r.is_read] if unread_only else rows
    return NotificationListResponse(
        items=[_serialize_notification(r) for r in filtered],
        total=len(filtered),
        unread_count=unread_count,
    )


def mark_notification_read(
    db: Session,
    *,
    user: User,
    notification_id: int,
) -> NotificationOut:
    """Mark one notification as read, enforcing strict recipient ownership."""
    notif = (
        db.execute(
            select(Notification)
            .options(joinedload(Notification.sender))
            .where(Notification.id == notification_id)
        )
        .scalar_one_or_none()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if notif.recipient_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access another user's notification.",
        )

    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notif)

    return _serialize_notification(notif)


def mark_all_notifications_read(db: Session, *, user: User) -> int:
    rows = list(
        db.execute(
            select(Notification).where(
                Notification.recipient_user_id == user.id,
                Notification.is_read.is_(False),
            )
        )
        .scalars()
        .all()
    )
    now_utc = datetime.now(timezone.utc)
    for r in rows:
        r.is_read = True
        r.read_at = now_utc
    db.commit()
    return len(rows)
