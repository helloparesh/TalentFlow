"""End-to-end integration tests covering ATS -> Interview Scheduling -> Offer E-Sign -> Onboarding."""

from __future__ import annotations

import os
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated SQLite test DB unless TEST_DATABASE_URL (e.g., MySQL in CI) is provided
TEST_DB_PATH = Path(__file__).resolve().parent / "test_talentflow.db"
TEST_UPLOAD_DIR = Path(__file__).resolve().parent / "test_uploads"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{TEST_DB_PATH}")
os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)
os.environ["AUTO_SEED_DEMO"] = "true"

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import Base, engine
from app.main import create_app


@pytest.fixture(scope="module")
def client():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    TEST_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    app = create_app()
    with TestClient(app) as tc:
        yield tc

    Base.metadata.drop_all(bind=engine)
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)


def test_full_hiring_lifecycle(client: TestClient) -> None:
    # 1. Authenticate as seeded HR admin
    login_res = client.post(
        "/api/auth/login",
        json={"email": "hr@ravionics.dev", "password": "Ravionics@2026"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create a new job posting
    job_res = client.post(
        "/api/jobs",
        headers=headers,
        json={
            "title": "Senior FastAPI Engineer",
            "department": "Core API",
            "location": "Remote",
            "employment_type": "FULL_TIME",
            "experience_min": 2,
            "experience_max": 5,
            "salary_min": 1500000,
            "salary_max": 2200000,
            "currency": "INR",
            "required_skills": ["Python", "FastAPI", "MySQL", "Docker"],
            "description": "Build scalable FastAPI services backed by MySQL and Docker.",
        },
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    # 3. Candidate applies via public Career Portal with resume upload
    apply_res = client.post(
        f"/api/public/jobs/{job_id}/apply",
        data={
            "full_name": "Riya Sen",
            "email": "riya.sen@example.com",
            "phone": "+91-9900011223",
            "location": "Bengaluru",
            "years_experience": "3.0",
            "skills": '["Python", "FastAPI", "MySQL", "Docker"]',
            "portfolio_url": "https://github.com/riyasen",
        },
        files={"resume": ("riya_resume.pdf", b"%PDF-1.4 fake resume content", "application/pdf")},
    )
    assert apply_res.status_code == 201
    app_data = apply_res.json()
    app_id = app_data["id"]
    tracking_code = app_data["tracking_code"]
    assert app_data["match_score"] == 100.0

    # Verify public status tracker works
    track_res = client.get(f"/api/public/applications/track/{tracking_code}")
    assert track_res.status_code == 200
    assert track_res.json()["stage"] == "APPLIED"

    # Verify DSA Top-K ranking returns Riya
    rank_res = client.get(f"/api/jobs/{job_id}/ranked-candidates?top_k=5", headers=headers)
    assert rank_res.status_code == 200
    assert rank_res.json()[0]["candidate"]["full_name"] == "Riya Sen"

    # 4. Automated Interview Scheduling (auto-pick earliest conflict-free slot)
    sched_res = client.post(
        "/api/interviews/auto-schedule",
        headers=headers,
        json={
            "application_id": app_id,
            "round_name": "System Architecture Round",
            "interview_type": "SYSTEM_DESIGN",
            "duration_minutes": 45,
            "auto_pick_earliest": True,
        },
    )
    assert sched_res.status_code == 201
    interview = sched_res.json()
    interview_id = interview["id"]

    # Verify double-booking exact same interviewer & slot returns 409 Conflict
    conflict_res = client.post(
        "/api/interviews/auto-schedule",
        headers=headers,
        json={
            "application_id": app_id,
            "interviewer_id": interview["interviewer_id"],
            "round_name": "Duplicate Round",
            "interview_type": "TECHNICAL",
            "scheduled_start": interview["scheduled_start"],
            "duration_minutes": 45,
            "auto_pick_earliest": False,
        },
    )
    assert conflict_res.status_code == 409

    # Download ICS calendar invite
    ics_res = client.get(f"/api/interviews/{interview_id}/ics")
    assert ics_res.status_code == 200
    assert "BEGIN:VCALENDAR" in ics_res.text

    # 5. Send Digital Offer Letter & Export PDF
    start_dt = (date.today() + timedelta(days=10)).isoformat()
    offer_res = client.post(
        "/api/offers",
        headers=headers,
        json={
            "application_id": app_id,
            "role_title": "Senior FastAPI Engineer",
            "department": "Core API",
            "base_salary": 1900000,
            "bonus": 150000,
            "equity_or_stipend": "ESOPs + Health Insurance",
            "currency": "INR",
            "start_date": start_dt,
            "expires_in_days": 7,
        },
    )
    assert offer_res.status_code == 201
    offer_token = offer_res.json()["token"]

    pdf_res = client.get(f"/api/public/offers/{offer_token}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    # 6. Candidate digitally signs & accepts the offer -> Auto-provisions Paperless Onboarding
    accept_res = client.post(
        f"/api/public/offers/{offer_token}/respond",
        json={"decision": "ACCEPTED", "signed_name": "Riya Sen"},
    )
    assert accept_res.status_code == 200
    accept_data = accept_res.json()
    assert accept_data["status"] == "ACCEPTED"
    onb_token = accept_data["onboarding_token"]
    assert onb_token is not None

    # 7. Paperless Onboarding: verify DAG locking, document upload, HR verification, and Day-1 sign-off
    onb_res = client.get(f"/api/public/onboarding/{onb_token}")
    assert onb_res.status_code == 200
    plan = onb_res.json()
    plan_id = plan["id"]
    tasks_by_key = {t["task_key"]: t for t in plan["tasks"]}
    assert tasks_by_key["kyc_identity"]["status"] == "PENDING"
    assert tasks_by_key["nda_sign"]["status"] == "LOCKED"

    # Attempt to complete locked NDA task -> must fail with 400
    locked_res = client.patch(
        f"/api/public/onboarding/{onb_token}/tasks/{tasks_by_key['nda_sign']['id']}",
        json={"status": "COMPLETED"},
    )
    assert locked_res.status_code == 400

    # Upload KYC & Tax documents and verify them as HR -> must unlock NDA
    for task_key, doc_type in [("kyc_identity", "GOVERNMENT_ID"), ("tax_bank_setup", "BANK_DETAILS")]:
        up = client.post(
            f"/api/public/onboarding/{onb_token}/documents",
            data={"doc_type": doc_type, "task_id": str(tasks_by_key[task_key]["id"])},
            files={"file": (f"{task_key}.pdf", b"%PDF-1.4 id proof", "application/pdf")},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]
        ver = client.patch(
            f"/api/onboarding/{plan_id}/documents/{doc_id}/verify",
            headers=headers,
            json={"verification_status": "VERIFIED", "reviewer_notes": "Looks good"},
        )
        assert ver.status_code == 200

    # Now NDA task must be unlocked (PENDING)! Upload & verify NDA
    refreshed = client.get(f"/api/public/onboarding/{onb_token}").json()
    refreshed_tasks = {t["task_key"]: t for t in refreshed["tasks"]}
    assert refreshed_tasks["nda_sign"]["status"] == "PENDING"

    nda_up = client.post(
        f"/api/public/onboarding/{onb_token}/documents",
        data={"doc_type": "SIGNED_NDA", "task_id": str(refreshed_tasks["nda_sign"]["id"])},
        files={"file": ("signed_nda.pdf", b"%PDF-1.4 nda", "application/pdf")},
    )
    assert nda_up.status_code == 201
    client.patch(
        f"/api/onboarding/{plan_id}/documents/{nda_up.json()['id']}/verify",
        headers=headers,
        json={"verification_status": "VERIFIED"},
    )

    # Complete remaining non-document tasks in DAG order
    for key in ("it_provisioning", "handbook_quiz", "day1_orientation"):
        curr_tasks = {t["task_key"]: t for t in client.get(f"/api/public/onboarding/{onb_token}").json()["tasks"]}
        res = client.patch(
            f"/api/public/onboarding/{onb_token}/tasks/{curr_tasks[key]['id']}",
            json={"status": "COMPLETED", "completed_by": "Riya Sen"},
        )
        assert res.status_code == 200

    # Approve Day-1 Readiness
    approve_res = client.post(f"/api/onboarding/{plan_id}/approve", headers=headers)
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "COMPLETED"
    assert approve_res.json()["readiness_percent"] == 100.0
