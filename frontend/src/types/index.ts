export type StageType = "APPLIED" | "SCREENING" | "INTERVIEW" | "OFFER" | "HIRED" | "REJECTED";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  department: string | null;
  is_active: boolean;
}

export interface Job {
  id: number;
  title: string;
  department: string;
  location: string;
  employment_type: "FULL_TIME" | "INTERNSHIP" | "CONTRACT";
  experience_min: number;
  experience_max: number;
  salary_min: number;
  salary_max: number;
  currency: string;
  required_skills: string[];
  description: string;
  status: "OPEN" | "PAUSED" | "CLOSED";
  created_at: string;
  applicant_count: number;
}

export interface Candidate {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  location: string | null;
  years_experience: number;
  skills: string[];
  resume_filename: string | null;
  portfolio_url: string | null;
  linkedin_url: string | null;
}

export interface ApplicationEvent {
  id: number;
  event_type: string;
  actor: string;
  details: string;
  created_at: string;
}

export interface Application {
  id: number;
  job_id: number;
  job_title: string | null;
  candidate_id: number;
  candidate: Candidate;
  stage: StageType;
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  source: string;
  notes: string | null;
  tracking_code: string;
  applied_at: string;
  updated_at: string;
  offer_token: string | null;
  offer_status: string | null;
  onboarding_token: string | null;
  onboarding_status: string | null;
  events: ApplicationEvent[];
}

export interface PublicTracking {
  tracking_code: string;
  candidate_name: string;
  job_title: string;
  department: string;
  stage: StageType;
  match_score: number;
  applied_at: string;
  interviews: Array<{
    id: number;
    round_name: string;
    interview_type: string;
    scheduled_start: string;
    scheduled_end: string;
    meeting_link: string;
    status: string;
  }>;
  offer_token: string | null;
  offer_status: string | null;
  onboarding_token: string | null;
  onboarding_status: string | null;
  events: ApplicationEvent[];
}

export interface SuggestedSlot {
  interviewer_id: number;
  interviewer_name: string;
  start: string;
  end: string;
}

export interface Interview {
  id: number;
  application_id: number;
  candidate_name: string | null;
  candidate_email: string | null;
  job_title: string | null;
  interviewer_id: number;
  interviewer_name: string | null;
  round_name: string;
  interview_type: string;
  scheduled_start: string;
  scheduled_end: string;
  meeting_link: string;
  status: string;
  score: number | null;
  feedback: string | null;
  ics_uid: string;
  created_at: string;
}

export interface AvailabilitySlot {
  id: number;
  interviewer_id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  timezone: string;
}

export interface Offer {
  id: number;
  application_id: number;
  token: string;
  candidate_name: string | null;
  candidate_email: string | null;
  role_title: string;
  department: string;
  base_salary: number;
  bonus: number;
  equity_or_stipend: string | null;
  currency: string;
  start_date: string;
  expires_at: string;
  terms_markdown: string;
  status: string;
  document_hash: string;
  signed_name: string | null;
  signed_ip: string | null;
  signed_at: string | null;
  decline_reason: string | null;
  onboarding_token: string | null;
  created_at: string;
}

export interface OnboardingTask {
  id: number;
  plan_id: number;
  task_key: string;
  title: string;
  category: string;
  description: string;
  prerequisite_keys: string[];
  requires_document: boolean;
  status: "LOCKED" | "PENDING" | "SUBMITTED" | "COMPLETED";
  completed_by: string | null;
  completed_at: string | null;
  sort_order: number;
}

export interface OnboardingDocument {
  id: number;
  plan_id: number;
  task_id: number | null;
  doc_type: string;
  file_name: string;
  mime_type: string;
  file_size: number;
  verification_status: "PENDING" | "VERIFIED" | "REJECTED";
  reviewer_notes: string | null;
  uploaded_at: string;
  verified_at: string | null;
}

export interface OnboardingPlan {
  id: number;
  application_id: number;
  portal_token: string;
  candidate_name: string | null;
  candidate_email: string | null;
  role_title: string | null;
  department: string | null;
  start_date: string;
  status: string;
  readiness_percent: number;
  hr_approved_at: string | null;
  created_at: string;
  tasks: OnboardingTask[];
  documents: OnboardingDocument[];
}

export interface DashboardMetrics {
  open_jobs: number;
  total_applications: number;
  interviews_scheduled: number;
  offers_pending: number;
  offers_accepted: number;
  onboarding_active: number;
  day1_ready_count: number;
  stage_breakdown: Record<string, number>;
}

export interface NotificationItem {
  id: number;
  recipient_email: string;
  channel: string;
  subject: string;
  body_preview: string;
  status: string;
  created_at: string;
}
