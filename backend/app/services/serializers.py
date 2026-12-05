"""Shared ORM-to-DTO serialization helpers."""

from __future__ import annotations

from app.dsa.ranking import compute_match_score
from app.models.entities import Application, Interview, Offer, OnboardingPlan
from app.schemas.dto import (
    ApplicationEventOut,
    ApplicationOut,
    CandidateOut,
    InterviewOut,
    JobOut,
    OfferOut,
    OnboardingDocumentOut,
    OnboardingPlanOut,
    OnboardingTaskOut,
)


def serialize_job(job, applicant_count: int = 0) -> JobOut:
    return JobOut(
        id=job.id,
        title=job.title,
        department=job.department,
        location=job.location,
        employment_type=job.employment_type,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        salary_min=float(job.salary_min),
        salary_max=float(job.salary_max),
        currency=job.currency,
        required_skills=list(job.required_skills or []),
        description=job.description,
        status=job.status,
        created_at=job.created_at,
        applicant_count=applicant_count,
    )


def serialize_application(app: Application, include_events: bool = True) -> ApplicationOut:
    job = app.job
    cand = app.candidate
    _, matched, missing = compute_match_score(
        required_skills=job.required_skills or [],
        exp_min=job.experience_min,
        exp_max=job.experience_max,
        candidate_skills=cand.skills or [],
        years_experience=float(cand.years_experience),
        has_resume=bool(cand.resume_filename),
        has_portfolio=bool(cand.portfolio_url or cand.linkedin_url),
    )
    return ApplicationOut(
        id=app.id,
        job_id=app.job_id,
        job_title=job.title,
        candidate_id=app.candidate_id,
        candidate=CandidateOut(
            id=cand.id,
            full_name=cand.full_name,
            email=cand.email,
            phone=cand.phone,
            location=cand.location,
            years_experience=float(cand.years_experience),
            skills=list(cand.skills or []),
            resume_filename=cand.resume_filename,
            portfolio_url=cand.portfolio_url,
            linkedin_url=cand.linkedin_url,
        ),
        stage=app.stage,
        match_score=float(app.match_score),
        matched_skills=matched,
        missing_skills=missing,
        source=app.source,
        notes=app.notes,
        tracking_code=app.tracking_code,
        applied_at=app.applied_at,
        updated_at=app.updated_at,
        offer_token=app.offer.token if app.offer else None,
        offer_status=app.offer.status if app.offer else None,
        onboarding_token=app.onboarding_plan.portal_token if app.onboarding_plan else None,
        onboarding_status=app.onboarding_plan.status if app.onboarding_plan else None,
        events=[ApplicationEventOut.model_validate(e) for e in app.events] if include_events else [],
    )


def serialize_interview(interview: Interview) -> InterviewOut:
    return InterviewOut(
        id=interview.id,
        application_id=interview.application_id,
        candidate_name=interview.application.candidate.full_name,
        candidate_email=interview.application.candidate.email,
        job_title=interview.application.job.title,
        interviewer_id=interview.interviewer_id,
        interviewer_name=interview.interviewer.full_name,
        round_name=interview.round_name,
        interview_type=interview.interview_type,
        scheduled_start=interview.scheduled_start,
        scheduled_end=interview.scheduled_end,
        meeting_link=interview.meeting_link,
        status=interview.status,
        score=interview.score,
        feedback=interview.feedback,
        ics_uid=interview.ics_uid,
        created_at=interview.created_at,
    )


def serialize_offer(offer: Offer) -> OfferOut:
    app = offer.application
    return OfferOut(
        id=offer.id,
        application_id=offer.application_id,
        token=offer.token,
        candidate_name=app.candidate.full_name,
        candidate_email=app.candidate.email,
        role_title=offer.role_title,
        department=offer.department,
        base_salary=float(offer.base_salary),
        bonus=float(offer.bonus),
        equity_or_stipend=offer.equity_or_stipend,
        currency=offer.currency,
        start_date=offer.start_date,
        expires_at=offer.expires_at,
        terms_markdown=offer.terms_markdown,
        status=offer.status,
        document_hash=offer.document_hash,
        signed_name=offer.signed_name,
        signed_ip=offer.signed_ip,
        signed_at=offer.signed_at,
        decline_reason=offer.decline_reason,
        onboarding_token=app.onboarding_plan.portal_token if app.onboarding_plan else None,
        created_at=offer.created_at,
    )


def serialize_onboarding(plan: OnboardingPlan) -> OnboardingPlanOut:
    app = plan.application
    return OnboardingPlanOut(
        id=plan.id,
        application_id=plan.application_id,
        portal_token=plan.portal_token,
        candidate_name=app.candidate.full_name,
        candidate_email=app.candidate.email,
        role_title=app.offer.role_title if app.offer else app.job.title,
        department=app.offer.department if app.offer else app.job.department,
        start_date=plan.start_date,
        status=plan.status,
        readiness_percent=float(plan.readiness_percent),
        hr_approved_at=plan.hr_approved_at,
        created_at=plan.created_at,
        tasks=[
            OnboardingTaskOut(
                id=t.id,
                plan_id=t.plan_id,
                task_key=t.task_key,
                title=t.title,
                category=t.category,
                description=t.description,
                prerequisite_keys=list(t.prerequisite_keys or []),
                requires_document=t.requires_document,
                status=t.status,
                completed_by=t.completed_by,
                completed_at=t.completed_at,
                sort_order=t.sort_order,
            )
            for t in plan.tasks
        ],
        documents=[
            OnboardingDocumentOut(
                id=d.id,
                plan_id=d.plan_id,
                task_id=d.task_id,
                doc_type=d.doc_type,
                file_name=d.file_name,
                mime_type=d.mime_type,
                file_size=d.file_size,
                verification_status=d.verification_status,
                reviewer_notes=d.reviewer_notes,
                uploaded_at=d.uploaded_at,
                verified_at=d.verified_at,
            )
            for d in plan.documents
        ],
    )
