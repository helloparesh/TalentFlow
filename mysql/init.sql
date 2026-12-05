-- TalentFlow: Talent Acquisition & Paperless Onboarding Database Schema (MySQL 8.0)
CREATE DATABASE IF NOT EXISTS talentflow
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE talentflow;

CREATE TABLE IF NOT EXISTS users (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL UNIQUE,
  full_name VARCHAR(150) NOT NULL,
  role ENUM('ADMIN', 'RECRUITER', 'INTERVIEWER', 'HIRING_MANAGER') NOT NULL DEFAULT 'RECRUITER',
  department VARCHAR(100) NULL,
  password_hash VARCHAR(255) NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_users_role (role)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS jobs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(180) NOT NULL,
  department VARCHAR(100) NOT NULL,
  location VARCHAR(120) NOT NULL,
  employment_type ENUM('FULL_TIME', 'INTERNSHIP', 'CONTRACT') NOT NULL DEFAULT 'FULL_TIME',
  experience_min INT NOT NULL DEFAULT 0,
  experience_max INT NOT NULL DEFAULT 5,
  salary_min DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  salary_max DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  currency VARCHAR(10) NOT NULL DEFAULT 'INR',
  required_skills JSON NOT NULL,
  description TEXT NOT NULL,
  status ENUM('OPEN', 'PAUSED', 'CLOSED') NOT NULL DEFAULT 'OPEN',
  created_by BIGINT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_jobs_created_by FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_jobs_status_dept (status, department)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS candidates (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(150) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  phone VARCHAR(40) NULL,
  location VARCHAR(120) NULL,
  years_experience DECIMAL(4, 1) NOT NULL DEFAULT 0.0,
  skills JSON NOT NULL,
  resume_filename VARCHAR(255) NULL,
  resume_path VARCHAR(500) NULL,
  portfolio_url VARCHAR(500) NULL,
  linkedin_url VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_candidates_exp (years_experience)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS applications (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  job_id BIGINT NOT NULL,
  candidate_id BIGINT NOT NULL,
  stage ENUM('APPLIED', 'SCREENING', 'INTERVIEW', 'OFFER', 'HIRED', 'REJECTED') NOT NULL DEFAULT 'APPLIED',
  match_score DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  source VARCHAR(80) NOT NULL DEFAULT 'CAREER_PORTAL',
  notes TEXT NULL,
  tracking_code VARCHAR(32) NOT NULL UNIQUE,
  applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_app_job FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
  CONSTRAINT fk_app_candidate FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
  UNIQUE KEY uq_job_candidate (job_id, candidate_id),
  INDEX idx_app_job_stage (job_id, stage),
  INDEX idx_app_score (match_score DESC)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS application_events (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT NOT NULL,
  event_type VARCHAR(64) NOT NULL,
  actor VARCHAR(150) NOT NULL,
  details TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_events_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
  INDEX idx_events_app_time (application_id, created_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS interviewer_availability (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  interviewer_id BIGINT NOT NULL,
  day_of_week TINYINT NOT NULL COMMENT '0=Monday .. 6=Sunday',
  start_time TIME NOT NULL,
  end_time TIME NOT NULL,
  timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
  CONSTRAINT fk_avail_interviewer FOREIGN KEY (interviewer_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_avail_interviewer_day (interviewer_id, day_of_week)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS interviews (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT NOT NULL,
  interviewer_id BIGINT NOT NULL,
  round_name VARCHAR(120) NOT NULL,
  interview_type ENUM('TECHNICAL', 'SYSTEM_DESIGN', 'HR', 'CULTURE') NOT NULL DEFAULT 'TECHNICAL',
  scheduled_start DATETIME NOT NULL,
  scheduled_end DATETIME NOT NULL,
  meeting_link VARCHAR(500) NOT NULL,
  status ENUM('SCHEDULED', 'COMPLETED', 'CANCELLED', 'RESCHEDULED') NOT NULL DEFAULT 'SCHEDULED',
  score INT NULL,
  feedback TEXT NULL,
  ics_uid VARCHAR(128) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_int_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
  CONSTRAINT fk_int_user FOREIGN KEY (interviewer_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_int_interviewer_window (interviewer_id, scheduled_start, scheduled_end),
  INDEX idx_int_app (application_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS offers (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT NOT NULL UNIQUE,
  token VARCHAR(64) NOT NULL UNIQUE,
  role_title VARCHAR(180) NOT NULL,
  department VARCHAR(100) NOT NULL,
  base_salary DECIMAL(12, 2) NOT NULL,
  bonus DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  equity_or_stipend VARCHAR(180) NULL,
  currency VARCHAR(10) NOT NULL DEFAULT 'INR',
  start_date DATE NOT NULL,
  expires_at DATETIME NOT NULL,
  terms_markdown TEXT NOT NULL,
  status ENUM('DRAFT', 'SENT', 'ACCEPTED', 'DECLINED', 'EXPIRED') NOT NULL DEFAULT 'SENT',
  document_hash VARCHAR(64) NOT NULL,
  signed_name VARCHAR(150) NULL,
  signed_ip VARCHAR(64) NULL,
  signed_user_agent VARCHAR(255) NULL,
  signed_at DATETIME NULL,
  decline_reason TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_offers_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
  INDEX idx_offers_status (status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS onboarding_plans (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  application_id BIGINT NOT NULL UNIQUE,
  portal_token VARCHAR(64) NOT NULL UNIQUE,
  start_date DATE NOT NULL,
  status ENUM('NOT_STARTED', 'IN_PROGRESS', 'READY_FOR_DAY_1', 'COMPLETED') NOT NULL DEFAULT 'NOT_STARTED',
  readiness_percent DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  hr_approved_by BIGINT NULL,
  hr_approved_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_onb_app FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
  CONSTRAINT fk_onb_approver FOREIGN KEY (hr_approved_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS onboarding_tasks (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  plan_id BIGINT NOT NULL,
  task_key VARCHAR(64) NOT NULL,
  title VARCHAR(200) NOT NULL,
  category ENUM('DOCUMENTS', 'IT_SETUP', 'POLICY', 'ORIENTATION') NOT NULL,
  description TEXT NOT NULL,
  prerequisite_keys JSON NOT NULL,
  requires_document TINYINT(1) NOT NULL DEFAULT 0,
  status ENUM('LOCKED', 'PENDING', 'SUBMITTED', 'COMPLETED') NOT NULL DEFAULT 'PENDING',
  completed_by VARCHAR(150) NULL,
  completed_at DATETIME NULL,
  sort_order INT NOT NULL DEFAULT 0,
  CONSTRAINT fk_tasks_plan FOREIGN KEY (plan_id) REFERENCES onboarding_plans(id) ON DELETE CASCADE,
  UNIQUE KEY uq_plan_task_key (plan_id, task_key),
  INDEX idx_tasks_plan_order (plan_id, sort_order)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS onboarding_documents (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  plan_id BIGINT NOT NULL,
  task_id BIGINT NULL,
  doc_type ENUM('GOVERNMENT_ID', 'TAX_ID', 'BANK_DETAILS', 'SIGNED_NDA', 'EDUCATION_CERT', 'OTHER') NOT NULL,
  file_name VARCHAR(255) NOT NULL,
  stored_path VARCHAR(500) NOT NULL,
  mime_type VARCHAR(120) NOT NULL,
  file_size BIGINT NOT NULL,
  verification_status ENUM('PENDING', 'VERIFIED', 'REJECTED') NOT NULL DEFAULT 'PENDING',
  reviewer_notes TEXT NULL,
  uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  verified_at DATETIME NULL,
  CONSTRAINT fk_docs_plan FOREIGN KEY (plan_id) REFERENCES onboarding_plans(id) ON DELETE CASCADE,
  CONSTRAINT fk_docs_task FOREIGN KEY (task_id) REFERENCES onboarding_tasks(id) ON DELETE SET NULL,
  INDEX idx_docs_plan_status (plan_id, verification_status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notification_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  recipient_email VARCHAR(255) NOT NULL,
  channel ENUM('EMAIL', 'ICS_INVITE', 'IN_APP') NOT NULL DEFAULT 'EMAIL',
  subject VARCHAR(255) NOT NULL,
  body_preview TEXT NOT NULL,
  status ENUM('SENT', 'QUEUED', 'LOGGED') NOT NULL DEFAULT 'LOGGED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_notif_email (recipient_email)
) ENGINE=InnoDB;
