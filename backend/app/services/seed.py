"""Idempotent demo data seeder for immediate evaluation of the full hiring funnel."""

from __future__ import annotations

import hashlib
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import generate_portal_token, hash_password
from app.dsa.ranking import compute_match_score
from app.models.entities import (
    Application,
    ApplicationEvent,
    Candidate,
    Interview,
    InterviewerAvailability,
    Job,
    Offer,
    User,
)
from app.services.notifications import dispatch_notification
from app.services.onboarding_service import provision_onboarding_plan, recompute_plan_progress


def compute_offer_hash(role: str, dept: str, base: float, start_date: date, cand_email: str) -> str:
    payload = f"{role}|{dept}|{base:.2f}|{start_date.isoformat()}|{cand_email}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def seed_demo_data(db: Session) -> None:
    """Populate realistic jobs, interviewers, candidates, offers, and onboarding plans once."""
    existing = db.scalar(select(func.count(User.id)))
    if existing and existing > 0:
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    demo_pw = hash_password("Ravionics@2026")

    recruiter = User(
        email="hr@ravionics.dev",
        full_name="Meera Nair",
        role="ADMIN",
        department="People Operations",
        password_hash=demo_pw,
    )
    interviewer_eng = User(
        email="ananya.eng@ravionics.dev",
        full_name="Ananya Sharma",
        role="INTERVIEWER",
        department="Engineering",
        password_hash=demo_pw,
    )
    interviewer_arch = User(
        email="rohan.arch@ravionics.dev",
        full_name="Rohan Deshmukh",
        role="INTERVIEWER",
        department="Cloud & Platform",
        password_hash=demo_pw,
    )
    db.add_all([recruiter, interviewer_eng, interviewer_arch])
    db.flush()

    # Mon-Fri availability for both interviewers
    for day in range(0, 5):
        db.add(
            InterviewerAvailability(
                interviewer_id=interviewer_eng.id,
                day_of_week=day,
                start_time=time(10, 0),
                end_time=time(13, 0),
                timezone="Asia/Kolkata",
            )
        )
        db.add(
            InterviewerAvailability(
                interviewer_id=interviewer_eng.id,
                day_of_week=day,
                start_time=time(14, 30),
                end_time=time(18, 30),
                timezone="Asia/Kolkata",
            )
        )
        db.add(
            InterviewerAvailability(
                interviewer_id=interviewer_arch.id,
                day_of_week=day,
                start_time=time(11, 0),
                end_time=time(17, 0),
                timezone="Asia/Kolkata",
            )
        )

    jobs = [
        Job(
            title="Full-Stack Development Intern",
            department="Engineering",
            location="Remote (India)",
            employment_type="INTERNSHIP",
            experience_min=0,
            experience_max=2,
            salary_min=Decimal("3000.00"),
            salary_max=Decimal("5000.00"),
            currency="INR",
            required_skills=["Python", "FastAPI", "React.js", "MySQL", "Docker", "GitHub Actions", "Nginx"],
            description=(
                "Design and ship scalable full-stack web applications using Python (FastAPI), React.js, MySQL, "
                "Docker, Nginx, and automated GitHub Actions CI/CD pipelines."
            ),
            status="OPEN",
            created_by=recruiter.id,
        ),
        Job(
            title="Backend Python & Distributed Systems Engineer",
            department="Platform",
            location="Bengaluru / Hybrid",
            employment_type="FULL_TIME",
            experience_min=2,
            experience_max=5,
            salary_min=Decimal("1400000.00"),
            salary_max=Decimal("2200000.00"),
            currency="INR",
            required_skills=["Python", "FastAPI", "MySQL", "DynamoDB", "AWS", "Docker", "DSA"],
            description=(
                "Architect high-throughput APIs in Python/FastAPI backed by MySQL and DynamoDB, "
                "with production observability and container orchestration."
            ),
            status="OPEN",
            created_by=recruiter.id,
        ),
        Job(
            title="Cloud DevOps & SRE Associate",
            department="Infrastructure",
            location="Remote",
            employment_type="FULL_TIME",
            experience_min=1,
            experience_max=4,
            salary_min=Decimal("1000000.00"),
            salary_max=Decimal("1600000.00"),
            currency="INR",
            required_skills=["Docker", "Nginx", "GitHub Actions", "AWS", "Ubuntu", "Route 53", "Cloudflare R2"],
            description=(
                "Manage Ubuntu production VMs, reverse-proxy Nginx static builds, DNS routing, "
                "and zero-downtime GitHub Actions deployment workflows."
            ),
            status="OPEN",
            created_by=recruiter.id,
        ),
    ]
    db.add_all(jobs)
    db.flush()

    candidates_spec = [
        {
            "full_name": "Aarav Kulkarni",
            "email": "aarav.k@example.com",
            "phone": "+91-98201-11223",
            "location": "Pune, IN",
            "years_experience": 1.0,
            "skills": ["Python", "FastAPI", "React.js", "MySQL", "Docker", "GitHub Actions", "Nginx", "DSA"],
            "resume_filename": "Aarav_Kulkarni_Resume.pdf",
            "portfolio_url": "https://github.com/aarav-k",
            "job": jobs[0],
            "stage": "OFFER",
            "tracking_code": "TRK-AARAV01",
            "notes": "Strong DSA interview & clean FastAPI + MySQL architecture.",
        },
        {
            "full_name": "Priya Verma",
            "email": "priya.v@example.com",
            "phone": "+91-98112-33445",
            "location": "Delhi, IN",
            "years_experience": 3.0,
            "skills": ["Python", "FastAPI", "MySQL", "AWS", "Docker", "DynamoDB", "DSA"],
            "resume_filename": "Priya_Verma_CV.pdf",
            "portfolio_url": "https://github.com/priyaverma",
            "job": jobs[1],
            "stage": "HIRED",
            "tracking_code": "TRK-PRIYA02",
            "notes": "Offer accepted and digital signature verified; onboarding in progress.",
        },
        {
            "full_name": "Kabir Mehta",
            "email": "kabir.m@example.com",
            "phone": "+91-97654-88990",
            "location": "Mumbai, IN",
            "years_experience": 0.5,
            "skills": ["Python", "React.js", "MySQL", "Docker", "Git"],
            "resume_filename": "Kabir_Mehta_Resume.pdf",
            "portfolio_url": "https://kabirmehta.dev",
            "job": jobs[0],
            "stage": "INTERVIEW",
            "tracking_code": "TRK-KABIR03",
            "notes": "Scheduled for Technical Screening with Ananya Sharma.",
        },
        {
            "full_name": "Sneha Iyer",
            "email": "sneha.iyer@example.com",
            "phone": "+91-99401-55667",
            "location": "Chennai, IN",
            "years_experience": 2.0,
            "skills": ["Docker", "Nginx", "GitHub Actions", "AWS", "Ubuntu", "Python"],
            "resume_filename": "Sneha_Iyer_Resume.pdf",
            "portfolio_url": "https://github.com/snehaiyer",
            "job": jobs[2],
            "stage": "SCREENING",
            "tracking_code": "TRK-SNEHA04",
            "notes": "Great production Nginx & CI/CD background.",
        },
        {
            "full_name": "Devansh Joshi",
            "email": "devansh.j@example.com",
            "phone": "+91-98980-44556",
            "location": "Jaipur, IN",
            "years_experience": 0.0,
            "skills": ["React.js", "HTML", "CSS", "JavaScript"],
            "resume_filename": None,
            "portfolio_url": None,
            "job": jobs[0],
            "stage": "APPLIED",
            "tracking_code": "TRK-DEVAN05",
            "notes": "Initial application received via Career Portal.",
        },
    ]

    created_apps: list[Application] = []
    for spec in candidates_spec:
        cand = Candidate(
            full_name=spec["full_name"],
            email=spec["email"],
            phone=spec["phone"],
            location=spec["location"],
            years_experience=Decimal(str(spec["years_experience"])),
            skills=spec["skills"],
            resume_filename=spec["resume_filename"],
            portfolio_url=spec["portfolio_url"],
        )
        db.add(cand)
        db.flush()

        job = spec["job"]
        score, _, _ = compute_match_score(
            required_skills=job.required_skills,
            exp_min=job.experience_min,
            exp_max=job.experience_max,
            candidate_skills=cand.skills,
            years_experience=float(cand.years_experience),
            has_resume=bool(cand.resume_filename),
            has_portfolio=bool(cand.portfolio_url),
        )
        app = Application(
            job_id=job.id,
            candidate_id=cand.id,
            stage=spec["stage"],
            match_score=Decimal(str(score)),
            source="CAREER_PORTAL",
            notes=spec["notes"],
            tracking_code=spec["tracking_code"],
        )
        db.add(app)
        db.flush()
        db.add(
            ApplicationEvent(
                application_id=app.id,
                event_type="APPLICATION_SUBMITTED",
                actor=cand.full_name,
                details=f"Applied for {job.title} (ATS Score: {score}%)",
            )
        )
        created_apps.append(app)

    # Create a future weekday interview for Kabir Mehta (app index 2)
    next_weekday = (now + timedelta(days=1)).replace(hour=10, minute=30, second=0, microsecond=0)
    while next_weekday.weekday() >= 5:
        next_weekday += timedelta(days=1)

    interview = Interview(
        application_id=created_apps[2].id,
        interviewer_id=interviewer_eng.id,
        round_name="Technical & DSA Screening",
        interview_type="TECHNICAL",
        scheduled_start=next_weekday,
        scheduled_end=next_weekday + timedelta(minutes=45),
        meeting_link="https://meet.jit.si/talentflow-kabir-tech-01",
        status="SCHEDULED",
        ics_uid="tf-demo-interview-kabir@ravionics.dev",
    )
    db.add(interview)
    db.add(
        ApplicationEvent(
            application_id=created_apps[2].id,
            event_type="INTERVIEW_SCHEDULED",
            actor="Meera Nair",
            details=f"Auto-scheduled with Ananya Sharma at {next_weekday.strftime('%Y-%m-%d %H:%M')}",
        )
    )

    # Create an active SENT digital offer for Aarav Kulkarni (app index 0) ready to e-sign in demo
    aarav_start = date.today() + timedelta(days=14)
    offer_aarav = Offer(
        application_id=created_apps[0].id,
        token="offer_demo_aarav_2026",
        role_title="Full-Stack Development Intern",
        department="Engineering",
        base_salary=Decimal("5000.00"),
        bonus=Decimal("3000.00"),
        equity_or_stipend="Completion Certificate + Pre-Placement Offer Review",
        currency="INR",
        start_date=aarav_start,
        expires_at=now + timedelta(days=10),
        terms_markdown=(
            "1. Duration: 3-month remote internship (2:00 PM - 11:00 PM IST).\n"
            "2. Compensation: Monthly fixed stipend plus performance incentive.\n"
            "3. Confidentiality & IP: Standard mutual NDA and clean-room IP assignment.\n"
            "4. Onboarding: Complete paperless KYC and NDA verification prior to Day 1."
        ),
        status="SENT",
        document_hash=compute_offer_hash(
            "Full-Stack Development Intern", "Engineering", 5000.0, aarav_start, "aarav.k@example.com"
        ),
    )
    db.add(offer_aarav)
    db.add(
        ApplicationEvent(
            application_id=created_apps[0].id,
            event_type="OFFER_SENT",
            actor="Meera Nair",
            details="Digital offer letter dispatched (token: offer_demo_aarav_2026)",
        )
    )

    # Create an ACCEPTED offer + active Paperless Onboarding plan for Priya Verma (app index 1)
    priya_start = date.today() + timedelta(days=7)
    offer_priya = Offer(
        application_id=created_apps[1].id,
        token="offer_demo_priya_2026",
        role_title="Backend Python & Distributed Systems Engineer",
        department="Platform",
        base_salary=Decimal("1800000.00"),
        bonus=Decimal("200000.00"),
        equity_or_stipend="ESOP Grant + Medical Insurance",
        currency="INR",
        start_date=priya_start,
        expires_at=now + timedelta(days=7),
        terms_markdown=(
            "1. Full-time employment in Platform Engineering.\n"
            "2. Annual base CTC + annual performance bonus.\n"
            "3. Remote-hybrid flexibility with company MacBook/Linux workstation."
        ),
        status="ACCEPTED",
        document_hash=compute_offer_hash(
            "Backend Python & Distributed Systems Engineer", "Platform", 1800000.0, priya_start, "priya.v@example.com"
        ),
        signed_name="Priya Verma",
        signed_ip="127.0.0.1",
        signed_user_agent="Mozilla/5.0",
        signed_at=now - timedelta(hours=6),
    )
    db.add(offer_priya)
    db.flush()

    db.refresh(created_apps[1])
    plan = provision_onboarding_plan(db, created_apps[1], start_date=priya_start, actor="System Automation")
    plan.portal_token = "onb_demo_priya_2026"
    # Mark first task completed so reviewer immediately sees topological DAG unlocking task 3 (NDA)
    for task in plan.tasks:
        if task.task_key == "kyc_identity":
            task.status = "COMPLETED"
            task.completed_by = "Priya Verma"
            task.completed_at = now - timedelta(hours=2)
    recompute_plan_progress(db, plan)

    dispatch_notification(
        db=db,
        recipient_email="aarav.k@example.com",
        subject="Digital Offer Letter from Ravionics — Full-Stack Development Intern",
        body="Review and electronically sign your offer letter at /offer/offer_demo_aarav_2026",
        channel="EMAIL",
    )
    db.commit()
