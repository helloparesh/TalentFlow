"""Paperless onboarding workflow orchestration powered by the DSA dependency DAG."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.security import generate_portal_token
from app.dsa.onboarding_dag import TaskNode, resolve_task_statuses
from app.models.entities import Application, ApplicationEvent, OnboardingPlan, OnboardingTask
from app.services.notifications import dispatch_notification

DEFAULT_ONBOARDING_TASKS = [
    {
        "task_key": "kyc_identity",
        "title": "Upload Government ID & Address Proof",
        "category": "DOCUMENTS",
        "description": "Upload Aadhaar/Passport/National ID for background & Day-1 badge verification.",
        "prerequisite_keys": [],
        "requires_document": True,
        "sort_order": 1,
    },
    {
        "task_key": "tax_bank_setup",
        "title": "Submit PAN / Tax ID & Payroll Bank Details",
        "category": "DOCUMENTS",
        "description": "Upload cancelled cheque or bank verification + tax identifier for payroll activation.",
        "prerequisite_keys": [],
        "requires_document": True,
        "sort_order": 2,
    },
    {
        "task_key": "nda_sign",
        "title": "Sign Mutual NDA & Code of Conduct",
        "category": "POLICY",
        "description": "Review IP assignment, confidentiality, and workplace ethics handbook and upload signed acknowledgement.",
        "prerequisite_keys": ["kyc_identity"],
        "requires_document": True,
        "sort_order": 3,
    },
    {
        "task_key": "it_provisioning",
        "title": "Cloud, GitHub & Workstation Provisioning",
        "category": "IT_SETUP",
        "description": "Unlocks once KYC and NDA are verified; triggers SSO, GitHub org invite, and VPN setup.",
        "prerequisite_keys": ["kyc_identity", "nda_sign"],
        "requires_document": False,
        "sort_order": 4,
    },
    {
        "task_key": "handbook_quiz",
        "title": "Complete Security & Engineering Handbook Review",
        "category": "POLICY",
        "description": "Confirm reading of OWASP, CI/CD deployment etiquette, and incident escalation rules.",
        "prerequisite_keys": ["nda_sign"],
        "requires_document": False,
        "sort_order": 5,
    },
    {
        "task_key": "day1_orientation",
        "title": "Confirm Day-1 Orientation & Team Buddy Session",
        "category": "ORIENTATION",
        "description": "Final readiness milestone confirming Day-1 schedule, equipment receipt, and buddy intro.",
        "prerequisite_keys": ["tax_bank_setup", "it_provisioning", "handbook_quiz"],
        "requires_document": False,
        "sort_order": 6,
    },
]


def recompute_plan_progress(db: Session, plan: OnboardingPlan) -> OnboardingPlan:
    """Re-evaluate DAG unlock states and readiness percentage."""
    nodes = [
        TaskNode(
            task_key=t.task_key,
            prerequisite_keys=t.prerequisite_keys or [],
            status=t.status,
        )
        for t in plan.tasks
    ]
    if not nodes:
        plan.readiness_percent = Decimal("0.00")
        return plan

    resolved = resolve_task_statuses(nodes)
    completed_count = 0
    started_any = False

    for task in plan.tasks:
        new_status = resolved[task.task_key]
        if task.status != new_status:
            task.status = new_status
        if task.status == "COMPLETED":
            completed_count += 1
            started_any = True
        elif task.status == "SUBMITTED":
            started_any = True

    pct = round((completed_count / len(plan.tasks)) * 100.0, 2)
    plan.readiness_percent = Decimal(f"{pct:.2f}")

    if plan.hr_approved_at is not None and completed_count == len(plan.tasks):
        plan.status = "COMPLETED"
    elif completed_count == len(plan.tasks):
        plan.status = "READY_FOR_DAY_1"
    elif started_any or len(plan.documents) > 0:
        plan.status = "IN_PROGRESS"
    else:
        plan.status = "NOT_STARTED"

    db.flush()
    return plan


def provision_onboarding_plan(
    db: Session,
    app: Application,
    start_date: date,
    actor: str = "System Automation",
) -> OnboardingPlan:
    """Idempotently provision a paperless onboarding checklist with prerequisite DAG tasks."""
    if app.onboarding_plan is not None:
        return app.onboarding_plan

    plan = OnboardingPlan(
        application_id=app.id,
        portal_token=generate_portal_token("onb_"),
        start_date=start_date,
        status="NOT_STARTED",
        readiness_percent=Decimal("0.00"),
    )
    db.add(plan)
    db.flush()

    for spec in DEFAULT_ONBOARDING_TASKS:
        initial_status = "PENDING" if not spec["prerequisite_keys"] else "LOCKED"
        task = OnboardingTask(
            plan_id=plan.id,
            task_key=spec["task_key"],
            title=spec["title"],
            category=spec["category"],
            description=spec["description"],
            prerequisite_keys=spec["prerequisite_keys"],
            requires_document=spec["requires_document"],
            status=initial_status,
            sort_order=spec["sort_order"],
        )
        db.add(task)

    db.flush()
    db.refresh(plan)
    recompute_plan_progress(db, plan)

    db.add(
        ApplicationEvent(
            application_id=app.id,
            event_type="ONBOARDING_PROVISIONED",
            actor=actor,
            details=f"Paperless onboarding checklist created (Start Date: {start_date.isoformat()})",
        )
    )
    dispatch_notification(
        db=db,
        recipient_email=app.candidate.email,
        subject=f"Welcome to {app.job.department}! Complete your Paperless Onboarding",
        body=(
            f"Hi {app.candidate.full_name},\n\n"
            f"Your offer for {app.job.title} is accepted! Access your Paperless Onboarding Portal "
            f"using token {plan.portal_token} before your Day 1 on {start_date.isoformat()}."
        ),
        channel="EMAIL",
    )
    return plan
