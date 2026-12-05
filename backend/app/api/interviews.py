"""Automated interview scheduling, conflict detection, ICS calendar invites, and scorecards."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.dsa.scheduler import (
    InterviewerSchedule,
    TimeInterval,
    WeeklyWindow,
    auto_assign_slot,
    has_conflict,
    merge_busy_intervals,
)
from app.models.entities import Application, ApplicationEvent, Interview, InterviewerAvailability, User
from app.schemas.dto import (
    AutoScheduleSuggestRequest,
    AvailabilityOut,
    AvailabilitySlotIn,
    InterviewFeedbackRequest,
    InterviewOut,
    InterviewRescheduleRequest,
    ScheduleInterviewRequest,
    SuggestedSlotOut,
)
from app.services.notifications import dispatch_notification
from app.services.offer_pdf import build_interview_ics
from app.services.serializers import serialize_interview

router = APIRouter(tags=["Automated Interview Scheduling"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _build_interviewer_schedules(
    db: Session, interviewer_ids: list[int] | None = None
) -> list[InterviewerSchedule]:
    stmt = select(User).options(selectinload(User.availability_windows)).where(User.is_active.is_(True))
    if interviewer_ids:
        stmt = stmt.where(User.id.in_(interviewer_ids))
    else:
        stmt = stmt.where(User.role.in_(["INTERVIEWER", "ADMIN", "HIRING_MANAGER"]))

    interviewers = db.scalars(stmt).all()
    if not interviewers:
        return []

    now = _utcnow()
    active_interviews = db.scalars(
        select(Interview).where(
            Interview.interviewer_id.in_([u.id for u in interviewers]),
            Interview.status == "SCHEDULED",
            Interview.scheduled_end >= now,
        )
    ).all()

    busy_by_user: dict[int, list[TimeInterval]] = {}
    for iv in active_interviews:
        busy_by_user.setdefault(iv.interviewer_id, []).append(
            TimeInterval(start=iv.scheduled_start, end=iv.scheduled_end)
        )

    schedules: list[InterviewerSchedule] = []
    for user in interviewers:
        if not user.availability_windows:
            continue
        windows = [
            WeeklyWindow(
                day_of_week=w.day_of_week,
                start_time=w.start_time,
                end_time=w.end_time,
            )
            for w in user.availability_windows
        ]
        busy = busy_by_user.get(user.id, [])
        schedules.append(
            InterviewerSchedule(
                interviewer_id=user.id,
                interviewer_name=user.full_name,
                weekly_windows=windows,
                busy_intervals=busy,
                active_interview_count=len(busy),
            )
        )
    return schedules


@router.get("/interviewers/availability", response_model=list[AvailabilityOut])
def list_availability(
    interviewer_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AvailabilityOut]:
    stmt = select(InterviewerAvailability).order_by(
        InterviewerAvailability.interviewer_id,
        InterviewerAvailability.day_of_week,
        InterviewerAvailability.start_time,
    )
    if interviewer_id is not None:
        stmt = stmt.where(InterviewerAvailability.interviewer_id == interviewer_id)
    return [AvailabilityOut.model_validate(row) for row in db.scalars(stmt).all()]


@router.put("/interviewers/{interviewer_id}/availability", response_model=list[AvailabilityOut])
def replace_interviewer_availability(
    interviewer_id: int,
    slots: list[AvailabilitySlotIn],
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AvailabilityOut]:
    user = db.get(User, interviewer_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Interviewer not found")

    for slot in slots:
        if slot.end_time <= slot.start_time:
            raise HTTPException(status_code=400, detail="Availability end_time must be after start_time")

    existing = db.scalars(
        select(InterviewerAvailability).where(InterviewerAvailability.interviewer_id == interviewer_id)
    ).all()
    for row in existing:
        db.delete(row)

    created: list[InterviewerAvailability] = []
    for slot in slots:
        item = InterviewerAvailability(
            interviewer_id=interviewer_id,
            day_of_week=slot.day_of_week,
            start_time=slot.start_time,
            end_time=slot.end_time,
            timezone=slot.timezone,
        )
        db.add(item)
        created.append(item)

    db.commit()
    for item in created:
        db.refresh(item)
    return [AvailabilityOut.model_validate(item) for item in created]


@router.post("/interviews/suggest-slots", response_model=list[SuggestedSlotOut])
def suggest_interview_slots(
    payload: AutoScheduleSuggestRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[SuggestedSlotOut]:
    """Use DSA interval merging + binary search + min-heap load balancing to suggest slots."""
    schedules = _build_interviewer_schedules(db, payload.interviewer_ids)
    if not schedules:
        raise HTTPException(status_code=400, detail="No interviewers have configured availability windows")

    now = _utcnow()
    # Start suggesting from at least 1 hour ahead, rounded up cleanly
    window_start = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    window_end = window_start + timedelta(days=payload.days_ahead)

    suggestions = auto_assign_slot(
        interviewers=schedules,
        window_start=window_start,
        window_end=window_end,
        duration_minutes=payload.duration_minutes,
        step_minutes=30,
        max_suggestions=payload.max_suggestions,
    )
    return [
        SuggestedSlotOut(
            interviewer_id=s.interviewer_id,
            interviewer_name=s.interviewer_name,
            start=s.start,
            end=s.end,
        )
        for s in suggestions
    ]


def _check_slot_conflicts(
    db: Session,
    interviewer_id: int,
    application_id: int,
    start: datetime,
    end: datetime,
    exclude_interview_id: int | None = None,
) -> None:
    iv_stmt = select(Interview).where(
        Interview.interviewer_id == interviewer_id,
        Interview.status == "SCHEDULED",
    )
    cand_stmt = select(Interview).where(
        Interview.application_id == application_id,
        Interview.status == "SCHEDULED",
    )
    if exclude_interview_id is not None:
        iv_stmt = iv_stmt.where(Interview.id != exclude_interview_id)
        cand_stmt = cand_stmt.where(Interview.id != exclude_interview_id)

    interviewer_busy = merge_busy_intervals(
        TimeInterval(start=row.scheduled_start, end=row.scheduled_end) for row in db.scalars(iv_stmt).all()
    )
    if has_conflict(interviewer_busy, start, end):
        raise HTTPException(
            status_code=409,
            detail="Conflict detected: interviewer already has a scheduled interview during this window",
        )

    candidate_busy = merge_busy_intervals(
        TimeInterval(start=row.scheduled_start, end=row.scheduled_end) for row in db.scalars(cand_stmt).all()
    )
    if has_conflict(candidate_busy, start, end):
        raise HTTPException(
            status_code=409,
            detail="Conflict detected: candidate already has another interview during this window",
        )


@router.post("/interviews/auto-schedule", response_model=InterviewOut, status_code=status.HTTP_201_CREATED)
def schedule_interview(
    payload: ScheduleInterviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewOut:
    app = db.scalar(
        select(Application)
        .options(selectinload(Application.candidate), selectinload(Application.job))
        .where(Application.id == payload.application_id)
    )
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")

    if payload.scheduled_start and payload.interviewer_id:
        start = payload.scheduled_start.replace(tzinfo=None)
        end = start + timedelta(minutes=payload.duration_minutes)
        interviewer = db.get(User, payload.interviewer_id)
        if interviewer is None:
            raise HTTPException(status_code=404, detail="Interviewer not found")
        _check_slot_conflicts(db, interviewer.id, app.id, start, end)
        chosen_interviewer_id = interviewer.id
    elif payload.auto_pick_earliest:
        ids = [payload.interviewer_id] if payload.interviewer_id else None
        schedules = _build_interviewer_schedules(db, ids)
        now = _utcnow()
        window_start = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        window_end = window_start + timedelta(days=14)
        suggestions = auto_assign_slot(
            interviewers=schedules,
            window_start=window_start,
            window_end=window_end,
            duration_minutes=payload.duration_minutes,
            step_minutes=30,
            max_suggestions=10,
        )
        # Filter out candidate's own busy slots
        cand_busy = merge_busy_intervals(
            TimeInterval(start=row.scheduled_start, end=row.scheduled_end)
            for row in db.scalars(
                select(Interview).where(Interview.application_id == app.id, Interview.status == "SCHEDULED")
            ).all()
        )
        chosen = next((s for s in suggestions if not has_conflict(cand_busy, s.start, s.end)), None)
        if chosen is None:
            raise HTTPException(status_code=409, detail="No conflict-free interview slot found in the next 14 days")
        chosen_interviewer_id = chosen.interviewer_id
        start = chosen.start
        end = chosen.end
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide both interviewer_id and scheduled_start, or enable auto_pick_earliest",
        )

    meeting_slug = secrets.token_hex(4)
    interview = Interview(
        application_id=app.id,
        interviewer_id=chosen_interviewer_id,
        round_name=payload.round_name,
        interview_type=payload.interview_type,
        scheduled_start=start,
        scheduled_end=end,
        meeting_link=f"https://meet.jit.si/talentflow-{app.id}-{meeting_slug}",
        status="SCHEDULED",
        ics_uid=f"tf-int-{app.id}-{meeting_slug}@ravionics.dev",
    )
    db.add(interview)

    if app.stage in ("APPLIED", "SCREENING"):
        app.stage = "INTERVIEW"

    interviewer_obj = db.get(User, chosen_interviewer_id)
    db.add(
        ApplicationEvent(
            application_id=app.id,
            event_type="INTERVIEW_SCHEDULED",
            actor=current_user.full_name,
            details=(
                f"{payload.round_name} scheduled with {interviewer_obj.full_name} "
                f"for {start.strftime('%Y-%m-%d %H:%M')} UTC"
            ),
        )
    )
    dispatch_notification(
        db=db,
        recipient_email=app.candidate.email,
        subject=f"Interview Invite: {app.job.title} — {payload.round_name}",
        body=(
            f"Hi {app.candidate.full_name},\n\nYour {payload.round_name} is confirmed for "
            f"{start.strftime('%Y-%m-%d %H:%M')} UTC with {interviewer_obj.full_name}.\n"
            f"Meeting Link: {interview.meeting_link}"
        ),
        channel="ICS_INVITE",
    )
    dispatch_notification(
        db=db,
        recipient_email=interviewer_obj.email,
        subject=f"Interviewer Calendar Invite: {app.candidate.full_name} ({app.job.title})",
        body=f"Round: {payload.round_name} at {start.strftime('%Y-%m-%d %H:%M')} UTC",
        channel="ICS_INVITE",
    )
    db.commit()

    loaded = db.scalar(
        select(Interview)
        .options(
            selectinload(Interview.application).selectinload(Application.candidate),
            selectinload(Interview.application).selectinload(Application.job),
            selectinload(Interview.interviewer),
        )
        .where(Interview.id == interview.id)
    )
    return serialize_interview(loaded)


@router.get("/interviews", response_model=list[InterviewOut])
def list_interviews(
    application_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[InterviewOut]:
    stmt = select(Interview).options(
        selectinload(Interview.application).selectinload(Application.candidate),
        selectinload(Interview.application).selectinload(Application.job),
        selectinload(Interview.interviewer),
    )
    if application_id is not None:
        stmt = stmt.where(Interview.application_id == application_id)
    stmt = stmt.order_by(Interview.scheduled_start.asc())
    return [serialize_interview(iv) for iv in db.scalars(stmt).all()]


@router.patch("/interviews/{interview_id}/feedback", response_model=InterviewOut)
def submit_interview_feedback(
    interview_id: int,
    payload: InterviewFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewOut:
    iv = db.scalar(
        select(Interview)
        .options(
            selectinload(Interview.application).selectinload(Application.candidate),
            selectinload(Interview.application).selectinload(Application.job),
            selectinload(Interview.interviewer),
        )
        .where(Interview.id == interview_id)
    )
    if iv is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    iv.score = payload.score
    iv.feedback = payload.feedback
    iv.status = payload.status

    db.add(
        ApplicationEvent(
            application_id=iv.application_id,
            event_type="INTERVIEW_FEEDBACK",
            actor=current_user.full_name,
            details=f"{iv.round_name} scored {payload.score}/5: {payload.feedback}",
        )
    )
    db.commit()
    db.refresh(iv)
    return serialize_interview(iv)


@router.patch("/interviews/{interview_id}/reschedule", response_model=InterviewOut)
def reschedule_interview(
    interview_id: int,
    payload: InterviewRescheduleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewOut:
    iv = db.scalar(
        select(Interview)
        .options(
            selectinload(Interview.application).selectinload(Application.candidate),
            selectinload(Interview.application).selectinload(Application.job),
            selectinload(Interview.interviewer),
        )
        .where(Interview.id == interview_id)
    )
    if iv is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    target_interviewer_id = payload.interviewer_id or iv.interviewer_id
    new_start = payload.scheduled_start.replace(tzinfo=None)
    new_end = new_start + timedelta(minutes=payload.duration_minutes)

    _check_slot_conflicts(
        db,
        interviewer_id=target_interviewer_id,
        application_id=iv.application_id,
        start=new_start,
        end=new_end,
        exclude_interview_id=iv.id,
    )

    iv.interviewer_id = target_interviewer_id
    iv.scheduled_start = new_start
    iv.scheduled_end = new_end
    iv.status = "SCHEDULED"

    db.add(
        ApplicationEvent(
            application_id=iv.application_id,
            event_type="INTERVIEW_RESCHEDULED",
            actor=current_user.full_name,
            details=f"{iv.round_name} moved to {new_start.strftime('%Y-%m-%d %H:%M')} UTC",
        )
    )
    db.commit()
    db.refresh(iv)
    return serialize_interview(iv)


@router.post("/interviews/{interview_id}/cancel", response_model=InterviewOut)
def cancel_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InterviewOut:
    iv = db.scalar(
        select(Interview)
        .options(
            selectinload(Interview.application).selectinload(Application.candidate),
            selectinload(Interview.application).selectinload(Application.job),
            selectinload(Interview.interviewer),
        )
        .where(Interview.id == interview_id)
    )
    if iv is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    iv.status = "CANCELLED"
    db.add(
        ApplicationEvent(
            application_id=iv.application_id,
            event_type="INTERVIEW_CANCELLED",
            actor=current_user.full_name,
            details=f"Cancelled {iv.round_name}",
        )
    )
    db.commit()
    db.refresh(iv)
    return serialize_interview(iv)


@router.get("/interviews/{interview_id}/ics")
def download_interview_ics(interview_id: int, db: Session = Depends(get_db)) -> Response:
    iv = db.scalar(
        select(Interview)
        .options(
            selectinload(Interview.application).selectinload(Application.candidate),
            selectinload(Interview.application).selectinload(Application.job),
            selectinload(Interview.interviewer),
        )
        .where(Interview.id == interview_id)
    )
    if iv is None:
        raise HTTPException(status_code=404, detail="Interview not found")

    ics_body = build_interview_ics(iv, iv.application)
    return Response(
        content=ics_body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="interview-{iv.id}.ics"'},
    )
