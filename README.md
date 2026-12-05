# TalentFlow — Talent Acquisition & Paperless Onboarding Platform

End-to-end hiring platform streamlining the journey from **job posting** to **Day 1 on the job**, built with **Python (FastAPI)**, **MySQL 8.0**, **React.js + Tailwind CSS**, **Nginx**, **Docker**, and **GitHub Actions**.

## Core Modules

1. **Applicant Tracking System (ATS)**
   - Public Career Portal for browsing open roles, uploading resumes, and tracking status via unique `TRK-*` codes.
   - Normalized MySQL pipeline tracking (`APPLIED` → `SCREENING` → `INTERVIEW` → `OFFER` → `HIRED` / `REJECTED`) with full `application_events` audit history.
   - **DSA Skill & Candidate Ranking (`backend/app/dsa/ranking.py`)**:
     - `SkillTrie` for $O(L + K)$ prefix skill autocomplete (`/api/skills/suggest`).
     - `rank_candidates_top_k` using a min-heap in $O(N \log K)$ combining weighted skill overlap, experience fit, and profile completeness.

2. **Automated Interview Scheduling**
   - Weekly recurring interviewer availability windows (`interviewer_availability`).
   - **DSA Interval Conflict Engine (`backend/app/dsa/scheduler.py`)**:
     - Merges busy blocks in $O(B \log B)$ and checks overlaps via `bisect_right` binary search in $O(\log B)$ (`has_conflict`).
     - Min-heap slot allocator (`auto_assign_slot`) balances earliest open times and active interviewer load.
   - Generates downloadable RFC-5545 `.ics` calendar invites and logs email/calendar dispatches.

3. **Digital Offer Letters**
   - Compensation breakdown builder (base salary, bonus, equity/stipend, Day-1 target date, expiration).
   - Generates downloadable PDF offer letters (`fpdf2`) with SHA-256 document verification digests.
   - Public candidate e-signature portal (`/api/public/offers/{token}`) recording legal signature, IP, user-agent, and UTC timestamp; acceptance automatically transitions the application to `HIRED` and triggers onboarding.

4. **Paperless Onboarding**
   - Automatically provisioned upon offer acceptance.
   - **DSA Dependency DAG (`backend/app/dsa/onboarding_dag.py`)**:
     - Kahn's topological sort ($O(V + E)$) prevents cyclic dependencies and unlocks downstream tasks (`LOCKED` → `PENDING`) only after prerequisites are `COMPLETED`.
   - Secure document upload & download (KYC ID, tax/bank info, signed NDA), HR document verification (`VERIFIED` / `REJECTED`), Day-1 readiness percentage meter, and final HR Day-1 sign-off.

## Architecture

```mermaid
flowchart LR
    U[Browser: Candidate / HR] --> N[Nginx Static + Reverse Proxy :80]
    N -->|Static React SPA| N
    N -->|/api/*| B[FastAPI Backend :8000]
    B --> M[(MySQL 8.0 :3306)]
    B --> S[(Uploads Storage)]
```

## Quick Start (Docker Compose + MySQL 8.0)

```bash
cp .env.example .env
docker compose up -d --build
```

- Web UI (Nginx + React): `http://localhost`
- FastAPI Interactive Docs (Swagger): `http://localhost/api/docs` (or `http://localhost:8000/docs`)
- Demo HR Login: `hr@ravionics.dev` / `Ravionics@2026`
- Pre-seeded Demo Tokens:
  - Candidate Tracking Codes: `TRK-AARAV01`, `TRK-KABIR03`, `TRK-PRIYA02`
  - Digital Offer E-Sign Token: `offer_demo_aarav_2026`
  - Paperless Onboarding Token: `onb_demo_priya_2026`

## Local Development (Without Docker)

### Backend (Python 3.11 + MySQL)
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env  # update DATABASE_URL to your MySQL instance
.venv/bin/pytest -v
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

## CI/CD & Ubuntu Server Deployment (GitHub Actions)

`.github/workflows/ci-cd.yml` executes four stages:
1. `backend-test-mysql`: Spins up a real `mysql:8.0` service container and runs the full `pytest` suite against MySQL.
2. `frontend-build`: Runs TypeScript typechecking (`tsc -b`) and Vite static production build.
3. `docker-build-push`: Publishes multi-stage backend & frontend Nginx images to `ghcr.io` on pushes to `main`.
4. `deploy-ubuntu-vm`: SSH deployment to any Ubuntu VM (AWS EC2, DigitalOcean, Hostinger, Azure, GCP) when repository variable `DEPLOY_ENABLED=true` and secrets (`VM_HOST`, `VM_USER`, `VM_SSH_KEY`, `VM_APP_DIR`) are configured. Host Nginx SSL reverse-proxy template is provided in `deploy/ubuntu-vm-nginx.conf`.
