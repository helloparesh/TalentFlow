"""Job postings, public career portal application flow, and DSA skill/candidate ranking."""

from __future__ import annotations

import json
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import generate_portal_token
from app.dsa.ranking import CandidateProfile, SkillTrie, compute_match_score, rank_candidates_top_k
from app.models.entities import Application, ApplicationEvent, Candidate, Job, User
from app.schemas.dto import (
    ApplicationOut,
    JobCreate,
    JobOut,
    JobUpdate,
    PublicTrackingOut,
)
from app.services.notifications import dispatch_notification
from app.services.serializers import serialize_application, serialize_job
from app.services.storage import save_upload

router = APIRouter(tags=["Jobs & Career Portal"])

BASE_SKILLS = [
    "Python",
    "FastAPI",
    "Django",
    "React.js",
    "TypeScript",
    "JavaScript",
    "MySQL",
    "PostgreSQL",
    "Amazon DynamoDB",
    "AWS",
    "Amazon Route 53",
    "Amazon SNS",
    "Cloudflare R2",
    "Docker",
    "GitHub Actions",
    "Nginx",
    "Ubuntu",
    "Node.js",
    "Java",
    "Data Structures & Algorithms",
    "Tailwind CSS",
    "SQLAlchemy",
]


def _job_counts(db: Session) -> dict[int, int]:
    rows = db.execute(select(Application.job_id, func.count(Application.id)).group_by(Application.job_id)).all()
    return {job_id: cnt for job_id, cnt in rows}


@router.get("/public/jobs", response_model=list[JobOut])
def list_public_jobs(db: Session = Depends(get_db)) -> list[JobOut]:
    jobs = db.scalars(select(Job).where(Job.status == "OPEN").order_by(Job.created_at.desc())).all()
    counts = _job_counts(db)
    return [serialize_job(j, counts.get(j.id, 0)) for j in jobs]


@router.post("/public/jobs/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
async def apply_to_job(
    job_id: int,
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    location: str = Form(""),
    years_experience: float = Form(0.0),
    skills: str = Form("[]"),
    portfolio_url: str = Form(""),
    linkedin_url: str = Form(""),
    notes: str = Form(""),
    resume: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    job = db.get(Job, job_id)
    if job is None or job.status != "OPEN":
        raise HTTPException(status_code=404, detail="Open job requisition not found")

    # Parse skills either as JSON array or comma-separated text
    parsed_skills: list[str]
    raw_skills = skills.strip()
    if raw_skills.startswith("["):
        try:
            loaded = json.loads(raw_skills)
            parsed_skills = [str(s).strip() for s in loaded if str(s).strip()]
        except json.JSONDecodeError:
            parsed_skills = []
    else:
        parsed_skills = [s.strip() for s in raw_skills.split(",") if s.strip()]

    resume_filename: str | None = None
    resume_path: str | None = None
    if resume and resume.filename:
        resume_filename, resume_path, _, _ = await save_upload(resume, f"resumes/job_{job_id}")

    norm_email = email.strip().lower()
    candidate = db.scalar(select(Candidate).where(Candidate.email == norm_email))
    if candidate is None:
        candidate = Candidate(
            full_name=full_name.strip(),
            email=norm_email,
            phone=phone.strip() or None,
            location=location.strip() or None,
            years_experience=Decimal(str(round(max(0.0, years_experience), 1))),
            skills=parsed_skills,
            resume_filename=resume_filename,
            resume_path=resume_path,
            portfolio_url=portfolio_url.strip() or None,
            linkedin_url=linkedin_url.strip() or None,
        )
        db.add(candidate)
        db.flush()
    else:
        candidate.full_name = full_name.strip()
        if phone.strip():
            candidate.phone = phone.strip()
        if location.strip():
            candidate.location = location.strip()
        candidate.years_experience = Decimal(str(round(max(0.0, years_experience), 1)))
        if parsed_skills:
            candidate.skills = parsed_skills
        if resume_filename:
            candidate.resume_filename = resume_filename
            candidate.resume_path = resume_path
        if portfolio_url.strip():
            candidate.portfolio_url = portfolio_url.strip()
        if linkedin_url.strip():
            candidate.linkedin_url = linkedin_url.strip()

    existing_app = db.scalar(
        select(Application).where(Application.job_id == job_id, Application.candidate_id == candidate.id)
    )
    if existing_app is not None:
        raise HTTPException(
            status_code=409,
            detail=f"You have already applied to this role (Tracking Code: {existing_app.tracking_code})",
        )

    score, _, _ = compute_match_score(
        required_skills=job.required_skills or [],
        exp_min=job.experience_min,
        exp_max=job.experience_max,
        candidate_skills=candidate.skills or [],
        years_experience=float(candidate.years_experience),
        has_resume=bool(candidate.resume_filename),
        has_portfolio=bool(candidate.portfolio_url or candidate.linkedin_url),
    )

    tracking_code = f"TRK-{generate_portal_token()[:8].upper()}"
    application = Application(
        job_id=job.id,
        candidate_id=candidate.id,
        stage="APPLIED",
        match_score=Decimal(str(score)),
        source="CAREER_PORTAL",
        notes=notes.strip() or None,
        tracking_code=tracking_code,
    )
    db.add(application)
    db.flush()

    db.add(
        ApplicationEvent(
            application_id=application.id,
            event_type="APPLICATION_SUBMITTED",
            actor=candidate.full_name,
            details=f"Applied via Career Portal (ATS Match Score: {score}%)",
        )
    )
    dispatch_notification(
        db=db,
        recipient_email=candidate.email,
        subject=f"Application Received: {job.title} ({tracking_code})",
        body=(
            f"Hi {candidate.full_name},\n\nThank you for applying for {job.title}. "
            f"Track your hiring progress anytime using tracking code: {tracking_code}."
        ),
        channel="EMAIL",
    )
    db.commit()

    loaded = db.scalar(
        select(Application)
        .options(
            selectinload(Application.job),
            selectinload(Application.candidate),
            selectinload(Application.events),
            selectinload(Application.offer),
            selectinload(Application.onboarding_plan),
        )
        .where(Application.id == application.id)
    )
    return serialize_application(loaded)


@router.get("/public/applications/track/{tracking_code}", response_model=PublicTrackingOut)
def track_application(tracking_code: str, db: Session = Depends(get_db)) -> PublicTrackingOut:
    app = db.scalar(
        select(Application)
        .options(
            selectinload(Application.job),
            selectinload(Application.candidate),
            selectinload(Application.events),
            selectinload(Application.interviews),
            selectinload(Application.offer),
            selectinload(Application.onboarding_plan),
        )
        .where(Application.tracking_code == tracking_code.strip().upper())
    )
    if app is None:
        raise HTTPException(status_code=404, detail="Tracking code not found")

    return PublicTrackingOut(
        tracking_code=app.tracking_code,
        candidate_name=app.candidate.full_name,
        job_title=app.job.title,
        department=app.job.department,
        stage=app.stage,
        match_score=float(app.match_score),
        applied_at=app.applied_at,
        interviews=[
            {
                "id": iv.id,
                "round_name": iv.round_name,
                "interview_type": iv.interview_type,
                "scheduled_start": iv.scheduled_start.isoformat(),
                "scheduled_end": iv.scheduled_end.isoformat(),
                "meeting_link": iv.meeting_link,
                "status": iv.status,
            }
            for iv in app.interviews
        ],
        offer_token=app.offer.token if app.offer else None,
        offer_status=app.offer.status if app.offer else None,
        onboarding_token=app.onboarding_plan.portal_token if app.onboarding_plan else None,
        onboarding_status=app.onboarding_plan.status if app.onboarding_plan else None,
        events=app.events,
    )


@router.get("/skills/suggest", response_model=list[str])
def suggest_skills(
    q: str = Query(default="", max_length=60),
    limit: int = Query(default=10, ge=1, le=25),
    db: Session = Depends(get_db),
) -> list[str]:
    """Autocomplete skills in O(L + K) using a prefix Trie populated from jobs and candidates."""
    trie = SkillTrie(BASE_SKILLS)
    for skills_list in db.scalars(select(Job.required_skills)).all():
        for sk in skills_list or []:
            trie.insert(sk)
    for skills_list in db.scalars(select(Candidate.skills)).all():
        for sk in skills_list or []:
            trie.insert(sk)
    return trie.search_prefix(q, limit=limit)


@router.get("/jobs", response_model=list[JobOut])
def list_all_jobs(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[JobOut]:
    jobs = db.scalars(select(Job).order_by(Job.created_at.desc())).all()
    counts = _job_counts(db)
    return [serialize_job(j, counts.get(j.id, 0)) for j in jobs]


@router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobOut:
    job = Job(
        title=payload.title,
        department=payload.department,
        location=payload.location,
        employment_type=payload.employment_type,
        experience_min=payload.experience_min,
        experience_max=max(payload.experience_min, payload.experience_max),
        salary_min=Decimal(str(payload.salary_min)),
        salary_max=Decimal(str(max(payload.salary_min, payload.salary_max))),
        currency=payload.currency.upper(),
        required_skills=[s.strip() for s in payload.required_skills if s.strip()],
        description=payload.description,
        status=payload.status,
        created_by=current_user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return serialize_job(job, 0)


@router.patch("/jobs/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> JobOut:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field in ("salary_min", "salary_max") and value is not None:
            setattr(job, field, Decimal(str(value)))
        else:
            setattr(job, field, value)

    db.commit()
    db.refresh(job)
    count = db.scalar(select(func.count(Application.id)).where(Application.job_id == job_id)) or 0
    return serialize_job(job, count)


@router.get("/jobs/{job_id}/ranked-candidates", response_model=list[ApplicationOut])
def get_ranked_candidates_for_job(
    job_id: int,
    top_k: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ApplicationOut]:
    """Use the DSA Min-Heap Top-K ranker to rank applicants for a requisition."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    apps = db.scalars(
        select(Application)
        .options(
            selectinload(Application.job),
            selectinload(Application.candidate),
            selectinload(Application.events),
            selectinload(Application.offer),
            selectinload(Application.onboarding_plan),
        )
        .where(Application.job_id == job_id, Application.stage != "REJECTED")
    ).all()

    by_cand_id = {a.candidate_id: a for a in apps}
    profiles = [
        CandidateProfile(
            candidate_id=a.candidate.id,
            full_name=a.candidate.full_name,
            skills=a.candidate.skills or [],
            years_experience=float(a.candidate.years_experience),
            has_resume=bool(a.candidate.resume_filename),
            has_portfolio=bool(a.candidate.portfolio_url or a.candidate.linkedin_url),
        )
        for a in apps
    ]
    ranked = rank_candidates_top_k(
        required_skills=job.required_skills or [],
        exp_min=job.experience_min,
        exp_max=job.experience_max,
        candidates=profiles,
        top_k=top_k,
    )
    return [serialize_application(by_cand_id[r.candidate_id], include_events=False) for r in ranked]
