"""Audit activity logging service."""

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.timetable import ActivityLog


def record_activity(
    db: Session,
    *,
    actor_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[int],
    summary: str,
    details: Optional[dict[str, Any]] = None,
) -> ActivityLog:
    """Append an activity log entry inside the current database transaction."""
    entry = ActivityLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        details=details,
    )
    db.add(entry)
    return entry
