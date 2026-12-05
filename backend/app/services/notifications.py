"""Email & calendar notification dispatcher with MySQL audit logging."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import NotificationLog

logger = logging.getLogger(__name__)


def dispatch_notification(
    db: Session,
    recipient_email: str,
    subject: str,
    body: str,
    channel: str = "EMAIL",
) -> NotificationLog:
    """Log every outgoing notification and optionally send via SMTP when configured."""
    settings = get_settings()
    status = "LOGGED"

    if settings.smtp_host and channel == "EMAIL":
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.smtp_from_email
            msg["To"] = recipient_email
            msg.set_content(body)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
                if settings.smtp_user and settings.smtp_password:
                    server.starttls()
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
            status = "SENT"
        except Exception as exc:
            logger.warning("SMTP dispatch failed (falling back to audit log): %s", exc)
            status = "QUEUED"

    entry = NotificationLog(
        recipient_email=recipient_email,
        channel=channel,
        subject=subject[:255],
        body_preview=body[:1000],
        status=status,
    )
    db.add(entry)
    return entry
