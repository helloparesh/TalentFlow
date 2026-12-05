"""Pydantic v2 request and response DTOs for TalentFlow."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

StageType = Literal["APPLIED", "SCREENING", "INTERVIEW", "OFFER", "HIRED", "REJECTED"]
EmploymentType = Literal["FULL_TIME", "INTERNSHIP", "CONTRACT"]
JobStatusType = Literal["OPEN", "PAUSED", "CLOSED"]
InterviewType = Literal["TECHNICAL", "SYSTEM_DESIGN", "HR", "CULTURE"]
DocType = Literal["GOVERNMENT_ID", "TAX_ID", "BANK_DETAILS", "SIGNED_NDA", "EDUCATION_CERT", "OTHER"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str
    department: str | None = None
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    department: str = Field(min_length=2, max_length=100)
    location: str = Field(min_length=2, max_length=120)
    employment_type: EmploymentType = "FULL_TIME"
    experience_min: int = Field(ge=0, le=30, default=0)
    experience_max: int = Field(ge=0, le=40, default=3)
    salary_min: float = Field(ge=0, default=0)
    salary_max: float = Field(ge=0, default=0)
    currency: str = Field(min_length=2, max_length=10, default="INR")
    required_skills: list[str] = Field(default_factory=list)
    description: str = Field(min_length=10)
    status: JobStatusType = "OPEN"


class JobUpdate(BaseModel):
    title: str | None = None
    department: str | None = None
    location: str | None = None
    employment_type: EmploymentType | None = None
    experience_min: int | None = None
    experience_max: int | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    currency: str | None = None
    required_skills: list[str] | None = None
    description: str | None = None
    status: JobStatusType | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    department: str
    location: str
    employment_type: str
    experience_min: int
    experience_max: int
    salary_min: float
    salary_max: float
    currency: str
    required_skills: list[str]
    description: str
    status: str
    created_at: datetime
    applicant_count: int = 0


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    phone: str | None = None
    location: str | None = None
    years_experience: float
    skills: list[str]
    resume_filename: str | None = None
    portfolio_url: str | None = None
    linkedin_url: str | None = None


class ApplicationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_type: str
    actor: str
    details: str
    created_at: datetime


class ApplicationStageUpdate(BaseModel):
    stage: StageType
    notes: str | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    job_title: str | None = None
    candidate_id: int
    candidate: CandidateOut
    stage: str
    match_score: float
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    source: str
    notes: str | None = None
    tracking_code: str
    applied_at: datetime
    updated_at: datetime
    offer_token: str | None = None
    offer_status: str | None = None
    onboarding_token: str | None = None
    onboarding_status: str | None = None
    events: list[ApplicationEventOut] = Field(default_factory=list)


class PublicTrackingOut(BaseModel):
    tracking_code: str
    candidate_name: str
    job_title: str
    department: str
    stage: str
    match_score: float
    applied_at: datetime
    interviews: list[dict] = Field(default_factory=list)
    offer_token: str | None = None
    offer_status: str | None = None
    onboarding_token: str | None = None
    onboarding_status: str | None = None
    events: list[ApplicationEventOut] = Field(default_factory=list)


class AvailabilitySlotIn(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    timezone: str = "Asia/Kolkata"


class AvailabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    interviewer_id: int
    day_of_week: int
    start_time: time
    end_time: time
    timezone: str


class AutoScheduleSuggestRequest(BaseModel):
    interviewer_ids: list[int] | None = None
    duration_minutes: int = Field(ge=15, le=180, default=45)
    days_ahead: int = Field(ge=1, le=21, default=7)
    max_suggestions: int = Field(ge=1, le=12, default=6)


class SuggestedSlotOut(BaseModel):
    interviewer_id: int
    interviewer_name: str
    start: datetime
    end: datetime


class ScheduleInterviewRequest(BaseModel):
    application_id: int
    interviewer_id: int | None = None
    round_name: str = Field(min_length=2, max_length=120, default="Technical Screening")
    interview_type: InterviewType = "TECHNICAL"
    scheduled_start: datetime | None = None
    duration_minutes: int = Field(ge=15, le=180, default=45)
    auto_pick_earliest: bool = True


class InterviewFeedbackRequest(BaseModel):
    score: int = Field(ge=1, le=5)
    feedback: str = Field(min_length=3)
    status: Literal["COMPLETED", "CANCELLED"] = "COMPLETED"


class InterviewRescheduleRequest(BaseModel):
    scheduled_start: datetime
    duration_minutes: int = Field(ge=15, le=180, default=45)
    interviewer_id: int | None = None


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    candidate_name: str | None = None
    candidate_email: str | None = None
    job_title: str | None = None
    interviewer_id: int
    interviewer_name: str | None = None
    round_name: str
    interview_type: str
    scheduled_start: datetime
    scheduled_end: datetime
    meeting_link: str
    status: str
    score: int | None = None
    feedback: str | None = None
    ics_uid: str
    created_at: datetime


class OfferCreate(BaseModel):
    application_id: int
    role_title: str = Field(min_length=2, max_length=180)
    department: str = Field(min_length=2, max_length=100)
    base_salary: float = Field(gt=0)
    bonus: float = Field(ge=0, default=0)
    equity_or_stipend: str | None = None
    currency: str = Field(min_length=2, max_length=10, default="INR")
    start_date: date
    expires_in_days: int = Field(ge=1, le=60, default=7)
    terms_markdown: str | None = None


class OfferRespondRequest(BaseModel):
    decision: Literal["ACCEPTED", "DECLINED"]
    signed_name: str | None = None
    decline_reason: str | None = None


class OfferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    token: str
    candidate_name: str | None = None
    candidate_email: str | None = None
    role_title: str
    department: str
    base_salary: float
    bonus: float
    equity_or_stipend: str | None = None
    currency: str
    start_date: date
    expires_at: datetime
    terms_markdown: str
    status: str
    document_hash: str
    signed_name: str | None = None
    signed_ip: str | None = None
    signed_at: datetime | None = None
    decline_reason: str | None = None
    onboarding_token: str | None = None
    created_at: datetime


class OnboardingTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    plan_id: int
    task_key: str
    title: str
    category: str
    description: str
    prerequisite_keys: list[str]
    requires_document: bool
    status: str
    completed_by: str | None = None
    completed_at: datetime | None = None
    sort_order: int


class OnboardingDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    plan_id: int
    task_id: int | None = None
    doc_type: str
    file_name: str
    mime_type: str
    file_size: int
    verification_status: str
    reviewer_notes: str | None = None
    uploaded_at: datetime
    verified_at: datetime | None = None


class OnboardingPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    portal_token: str
    candidate_name: str | None = None
    candidate_email: str | None = None
    role_title: str | None = None
    department: str | None = None
    start_date: date
    status: str
    readiness_percent: float
    hr_approved_at: datetime | None = None
    created_at: datetime
    tasks: list[OnboardingTaskOut] = Field(default_factory=list)
    documents: list[OnboardingDocumentOut] = Field(default_factory=list)


class TaskUpdateRequest(BaseModel):
    status: Literal["SUBMITTED", "COMPLETED", "PENDING"]
    completed_by: str | None = None


class DocumentVerifyRequest(BaseModel):
    verification_status: Literal["VERIFIED", "REJECTED"]
    reviewer_notes: str | None = None


class NotificationLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    recipient_email: str
    channel: str
    subject: str
    body_preview: str
    status: str
    created_at: datetime


class DashboardMetricsOut(BaseModel):
    open_jobs: int
    total_applications: int
    interviews_scheduled: int
    offers_pending: int
    offers_accepted: int
    onboarding_active: int
    day1_ready_count: int
    stage_breakdown: dict[str, int]
