"""Paperless onboarding workflows, DAG prerequisite resolution, and document verification."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import (
    Application,
    ApplicationEvent,
    OnboardingDocument,
    OnboardingPlan,
    OnboardingTask,
    User,
)
from app.schemas.dto import (
    DocType,
    DocumentVerifyRequest,
    OnboardingDocumentOut,
    OnboardingPlanOut,
    TaskUpdateRequest,
)
from app.services.notifications import dispatch_notification
from app.services.onboarding_service import provision_onboarding_plan, recompute_plan_progress
from app.services.serializers import serialize_onboarding
from app.services.storage import resolve_stored_file, save_upload

router = APIRouter(tags=["Paperless Onboarding"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _plan_query():
    return select(OnboardingPlan).options(
        selectinload(OnboardingPlan.application).selectinload(Application.candidate),
        selectinload(OnboardingPlan.application).selectinload(Application.job),
        selectinload(OnboardingPlan.application).selectinload(Application.offer),
        selectinload(OnboardingPlan.tasks),
        selectinload(OnboardingPlan.documents),
    )


@router.get("/onboarding", response_model=list[OnboardingPlanOut])
def list_onboarding_plans(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[OnboardingPlanOut]:
    plans = db.scalars(_plan_query().order_by(OnboardingPlan.created_at.desc())).all()
    return [serialize_onboarding(p) for p in plans]


@router.post("/onboarding/provision/{application_id}", response_model=OnboardingPlanOut)
def manually_provision_onboarding(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OnboardingPlanOut:
    app = db.scalar(
        select(Application)
        .options(
            selectinload(Application.candidate),
            selectinload(Application.job),
            selectinload(Application.offer),
            selectinload(Application.onboarding_plan),
        )
        .where(Application.id == application_id)
    )
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")

    start_dt = app.offer.start_date if app.offer else datetime.now(timezone.utc).date()
    plan = provision_onboarding_plan(db, app, start_date=start_dt, actor=current_user.full_name)
    db.commit()
    db.expire_all()
    loaded = db.scalar(_plan_query().where(OnboardingPlan.id == plan.id))
    return serialize_onboarding(loaded)


@router.get("/public/onboarding/{token}", response_model=OnboardingPlanOut)
def get_onboarding_portal(token: str, db: Session = Depends(get_db)) -> OnboardingPlanOut:
    plan = db.scalar(_plan_query().where(OnboardingPlan.portal_token == token))
    if plan is None:
        raise HTTPException(status_code=404, detail="Onboarding portal token not found")
    return serialize_onboarding(plan)


@router.patch("/public/onboarding/{token}/tasks/{task_id}", response_model=OnboardingPlanOut)
def update_onboarding_task(
    token: str,
    task_id: int,
    payload: TaskUpdateRequest,
    db: Session = Depends(get_db),
) -> OnboardingPlanOut:
    plan = db.scalar(_plan_query().where(OnboardingPlan.portal_token == token))
    if plan is None:
        raise HTTPException(status_code=404, detail="Onboarding portal token not found")

    task = next((t for t in plan.tasks if t.id == task_id), None)
    if task is None:
        raise HTTPException(status_code=404, detail="Onboarding task not found")

    if task.status == "LOCKED":
        raise HTTPException(
            status_code=400,
            detail=f"Task '{task.title}' is locked until prerequisites ({', '.join(task.prerequisite_keys)}) are completed",
        )

    if task.requires_document and payload.status in ("SUBMITTED", "COMPLETED"):
        has_doc = any(d.task_id == task.id for d in plan.documents)
        if not has_doc:
            raise HTTPException(
                status_code=400,
                detail="Please upload the required document before completing this task",
            )

    task.status = payload.status
    if payload.status == "COMPLETED":
        task.completed_at = _utcnow()
        task.completed_by = payload.completed_by or plan.application.candidate.full_name
    elif payload.status == "PENDING":
        task.completed_at = None

    recompute_plan_progress(db, plan)
    db.commit()
    db.expire_all()
    loaded = db.scalar(_plan_query().where(OnboardingPlan.id == plan.id))
    return serialize_onboarding(loaded)


@router.post(
    "/public/onboarding/{token}/documents",
    response_model=OnboardingDocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_onboarding_document(
    token: str,
    doc_type: DocType = Form(...),
    task_id: int | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> OnboardingDocumentOut:
    plan = db.scalar(_plan_query().where(OnboardingPlan.portal_token == token))
    if plan is None:
        raise HTTPException(status_code=404, detail="Onboarding portal token not found")

    linked_task: OnboardingTask | None = None
    if task_id is not None:
        linked_task = next((t for t in plan.tasks if t.id == task_id), None)
        if linked_task is None:
            raise HTTPException(status_code=404, detail="Linked onboarding task not found")
        if linked_task.status == "LOCKED":
            raise HTTPException(status_code=400, detail="Cannot upload to a locked task")

    orig_name, stored_path, mime, size = await save_upload(file, f"onboarding/plan_{plan.id}")
    doc = OnboardingDocument(
        plan_id=plan.id,
        task_id=linked_task.id if linked_task else None,
        doc_type=doc_type,
        file_name=orig_name,
        stored_path=stored_path,
        mime_type=mime,
        file_size=size,
        verification_status="PENDING",
    )
    db.add(doc)

    if linked_task is not None and linked_task.status == "PENDING":
        linked_task.status = "SUBMITTED"

    db.flush()
    db.refresh(plan)
    recompute_plan_progress(db, plan)
    db.commit()
    db.refresh(doc)
    return OnboardingDocumentOut.model_validate(doc)


@router.get("/public/onboarding/{token}/documents/{doc_id}/download")
def download_onboarding_document(token: str, doc_id: int, db: Session = Depends(get_db)) -> FileResponse:
    plan = db.scalar(_plan_query().where(OnboardingPlan.portal_token == token))
    if plan is None:
        raise HTTPException(status_code=404, detail="Onboarding portal token not found")

    doc = next((d for d in plan.documents if d.id == doc_id), None)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    path = resolve_stored_file(doc.stored_path)
    return FileResponse(path=str(path), media_type=doc.mime_type, filename=doc.file_name)


@router.patch("/onboarding/{plan_id}/documents/{doc_id}/verify", response_model=OnboardingPlanOut)
def verify_onboarding_document(
    plan_id: int,
    doc_id: int,
    payload: DocumentVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OnboardingPlanOut:
    plan = db.scalar(_plan_query().where(OnboardingPlan.id == plan_id))
    if plan is None:
        raise HTTPException(status_code=404, detail="Onboarding plan not found")

    doc = next((d for d in plan.documents if d.id == doc_id), None)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    doc.verification_status = payload.verification_status
    doc.reviewer_notes = payload.reviewer_notes
    doc.verified_at = _utcnow()

    if doc.task_id is not None:
        task = next((t for t in plan.tasks if t.id == doc.task_id), None)
        if task is not None:
            if payload.verification_status == "VERIFIED":
                task.status = "COMPLETED"
                task.completed_by = current_user.full_name
                task.completed_at = _utcnow()
            else:
                task.status = "PENDING"
                task.completed_at = None

    recompute_plan_progress(db, plan)
    db.add(
        ApplicationEvent(
            application_id=plan.application_id,
            event_type="ONBOARDING_DOC_REVIEWED",
            actor=current_user.full_name,
            details=f"Document '{doc.file_name}' marked {payload.verification_status}",
        )
    )
    db.commit()
    db.expire_all()
    loaded = db.scalar(_plan_query().where(OnboardingPlan.id == plan.id))
    return serialize_onboarding(loaded)


@router.post("/onboarding/{plan_id}/approve", response_model=OnboardingPlanOut)
def approve_day1_readiness(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OnboardingPlanOut:
    plan = db.scalar(_plan_query().where(OnboardingPlan.id == plan_id))
    if plan is None:
        raise HTTPException(status_code=404, detail="Onboarding plan not found")

    if float(plan.readiness_percent) < 100.0:
        raise HTTPException(
            status_code=400,
            detail="All onboarding checklist tasks must be completed before Day-1 HR sign-off",
        )

    plan.hr_approved_by = current_user.id
    plan.hr_approved_at = _utcnow()
    plan.status = "COMPLETED"

    db.add(
        ApplicationEvent(
            application_id=plan.application_id,
            event_type="DAY1_APPROVED",
            actor=current_user.full_name,
            details="Paperless onboarding verified and cleared for Day 1!",
        )
    )
    dispatch_notification(
        db=db,
        recipient_email=plan.application.candidate.email,
        subject="You are Cleared for Day 1!",
        body=f"Hi {plan.application.candidate.full_name}, HR has signed off on your onboarding. See you on Day 1!",
        channel="EMAIL",
    )
    db.commit()
    db.expire_all()
    loaded = db.scalar(_plan_query().where(OnboardingPlan.id == plan.id))
    return serialize_onboarding(loaded)
