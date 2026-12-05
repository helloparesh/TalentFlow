"""Notification audit log endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import NotificationLog, User
from app.schemas.dto import NotificationLogOut

router = APIRouter(tags=["Notifications"])


@router.get("/notifications", response_model=list[NotificationLogOut])
def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[NotificationLogOut]:
    rows = db.scalars(
        select(NotificationLog).order_by(NotificationLog.created_at.desc()).limit(limit)
    ).all()
    return [NotificationLogOut.model_validate(r) for r in rows]
