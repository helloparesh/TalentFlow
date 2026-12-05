"""ATS pipeline, candidate filtering, stage transitions, and analytics metrics."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import (
    Application,
    ApplicationEvent,
    Candidate,
    Interview,
    Job,
    Offer,
    OnboardingPlan,
    User,
)
from app.schemas.dto import ApplicationOut, ApplicationStageUpdate, DashboardMetricsOut
from app.services.notifications import dispatch_notification
from app.services.serializers import serialize_application

router = APIRouter(tags=["Applications & ATS"])


def _base_app_query():
    return select(Application).options(
        selectinload(Application.job),
        selectinload(Application.candidate),
        selectinload(Application.events),
        selectinload(Application.offer),
        selectinload(Application.onboarding_plan),
    )


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(
    job_id: int | None = Query(default=None),
    stage: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ApplicationOut]:
    stmt = _base_app_query()
    if job_id is not None:
        stmt = stmt.where(Application.job_id == job_id)
    if stage:
        stmt = stmt.where(Application.stage == stage.upper())
    if q and q.strip():
        term = f"%{q.strip()}%"
        stmt = stmt.join(Application.candidate).where(
            or_(
                Candidate.full_name.ilike(term),
                Candidate.email.ilike(term),
                Application.tracking_code.ilike(term),
            )
        )

    stmt = stmt.order_by(Application.match_score.desc(), Application.applied_at.desc())
    apps = db.scalars(stmt).all()
    return [serialize_application(a) for a in apps]


@router.get("/applications/{app_id}", response_model=ApplicationOut)
def get_application(
    app_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApplicationOut:
    app = db.scalar(_base_app_query().where(Application.id == app_id))
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return serialize_application(app)


@router.patch("/applications/{app_id}/stage", response_model=ApplicationOut)
def update_application_stage(
    app_id: int,
    payload: ApplicationStageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApplicationOut:
    app = db.scalar(_base_app_query().where(Application.id == app_id))
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")

    prev_stage = app.stage
    app.stage = payload.stage
    if payload.notes is not None:
        app.notes = payload.notes

    detail = f"Stage moved from {prev_stage} to {payload.stage}"
    if payload.notes:
        detail = f"{detail} — {payload.notes}"

    db.add(
        ApplicationEvent(
            application_id=app.id,
            event_type="STAGE_CHANGED",
            actor=current_user.full_name,
            details=detail,
        )
    )
    if prev_stage != payload.stage:
        dispatch_notification(
            db=db,
            recipient_email=app.candidate.email,
            subject=f"Application Update: {app.job.title} ({app.tracking_code})",
            body=f"Hi {app.candidate.full_name}, your application status is now: {payload.stage}.",
            channel="EMAIL",
        )
    db.commit()
    db.refresh(app)
    return serialize_application(app)


@router.get("/dashboard/metrics", response_model=DashboardMetricsOut)
def get_dashboard_metrics(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DashboardMetricsOut:
    open_jobs = db.scalar(select(func.count(Job.id)).where(Job.status == "OPEN")) or 0
    total_apps = db.scalar(select(func.count(Application.id))) or 0
    interviews_scheduled = db.scalar(
        select(func.count(Interview.id)).where(Interview.status == "SCHEDULED")
    ) or 0
    offers_pending = db.scalar(select(func.count(Offer.id)).where(Offer.status == "SENT")) or 0
    offers_accepted = db.scalar(select(func.count(Offer.id)).where(Offer.status == "ACCEPTED")) or 0
    onboarding_active = db.scalar(
        select(func.count(OnboardingPlan.id)).where(OnboardingPlan.status.in_(["NOT_STARTED", "IN_PROGRESS"]))
    ) or 0
    day1_ready_count = db.scalar(
        select(func.count(OnboardingPlan.id)).where(OnboardingPlan.status.in_(["READY_FOR_DAY_1", "COMPLETED"]))
    ) or 0

    stage_rows = db.execute(
        select(Application.stage, func.count(Application.id)).group_by(Application.stage)
    ).all()
    breakdown = {s: 0 for s in ["APPLIED", "SCREENING", "INTERVIEW", "OFFER", "HIRED", "REJECTED"]}
    for stage_name, cnt in stage_rows:
        breakdown[stage_name] = cnt

    return DashboardMetricsOut(
        open_jobs=open_jobs,
        total_applications=total_apps,
        interviews_scheduled=interviews_scheduled,
        offers_pending=offers_pending,
        offers_accepted=offers_accepted,
        onboarding_active=onboarding_active,
        day1_ready_count=day1_ready_count,
        stage_breakdown=breakdown,
    )
