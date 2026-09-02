# 🚀 AI Recruitment Assistant

## 📌 Project Overview

**AI Recruitment Assistant** is an AI-powered recruitment system that helps HR teams evaluate multiple candidates automatically.

Instead of manually reading dozens of resumes, the recruiter only needs to:

1. Enter the Job Title
2. Paste the Job Description
3. Upload multiple candidate CVs (PDF)
4. Choose how many top candidates they want to receive (Top K)
5. Click **Analyze**

The system automatically:

- Extracts job requirements
- Extracts structured candidate information
- Compares every candidate against the job
- Ranks candidates based on multiple factors
- Generates AI explanations
- Allows the recruiter to ask follow-up questions about any candidate

---

# 🎯 Problem Statement

Recruiters often receive tens or even hundreds of CVs for a single position.

Reading every CV manually is:

- Time consuming
- Repetitive
- Inconsistent
- Easy to miss qualified candidates

This project automates the first screening process using AI while still allowing the recruiter to make the final hiring decision.

---

# 🏗️ High-Level Architecture

```
                Next.js Frontend
                       │
                 REST API Calls
                       │
                       ▼
                FastAPI Backend
                       │
        ┌──────────────┴──────────────┐
        │                             │
        ▼                             ▼
 PostgreSQL Database         AI Services
                             ├── Claude
                             └── OpenAI Embeddings
```

---

# 🔄 Complete System Flow

```
Recruiter Opens Website

        │

        ▼

Enter Job Title

        │

        ▼

Paste Job Description

        │

        ▼

Upload Multiple CVs

        │

        ▼

Choose Top K

        │

        ▼

Click Analyze

────────────────────────────────────────

Backend Starts Processing

────────────────────────────────────────

Save Job

↓

Extract Job Requirements

↓

Extract Candidate Information

↓

Generate Embeddings

↓

Compare Candidates

↓

Calculate Scores

↓

Generate AI Analysis

↓

Save Results

↓

Return Ranked Candidates

────────────────────────────────────────

Frontend Displays Results

↓

Recruiter Opens Candidate

↓

Recruiter Asks AI Questions
```

---

# 🖥️ Frontend

## Responsibility

The frontend is responsible only for the user experience.

It **does not perform any AI processing**.

Its responsibilities are:

- Display forms
- Upload CVs
- Send requests to the backend
- Display candidate rankings
- Display AI explanations
- Display recruiter chat

---

# ⚙️ Backend

## Responsibility

The backend is the brain of the application.

It is responsible for:

- Receiving requests
- Reading PDF files
- Calling Claude
- Calling OpenAI Embeddings
- Ranking candidates
- Saving data into PostgreSQL
- Returning results

Almost all business logic exists in the backend.

---

# 🗄️ Database

The project uses PostgreSQL.

The core tables are Jobs, Candidates, and Matches, plus Users (accounts/roles), Applications
(a candidate applying to a job), and Screening Runs/Results (persisted history of each AI evaluation).

---

## Jobs

Represents one hiring position.

Example:

```
AI Engineer
```

Stores:

- Job title
- Original job description
- Structured requirements extracted by AI
- Creation date

---

## Candidates

Represents one uploaded CV.

Stores:

- Candidate name
- Resume text
- Structured candidate information
- Creation date

---

## Matches

Represents the relationship between one candidate and one job.

Example:

```
Ahmed

↓

AI Engineer

↓

Match Score = 92%
```

This table stores:

- Match Score
- ATS Score
- Ranking
- AI Analysis
- Recommendation

A candidate can apply to multiple jobs, therefore every job has a different Match record.

---

# 📄 Step 1 — Creating a Job

The recruiter enters:

```
Job Title

AI Engineer
```

Then pastes:

```
We are looking for an AI Engineer.

Requirements:

Python

FastAPI

Docker

3+ years experience
```

The backend stores the **original job description exactly as entered**.

Nothing is modified or lost.

---

# 🤖 Step 2 — Extracting Job Requirements

The original paragraph is useful for humans but difficult for software to compare.

Therefore Claude converts it into structured JSON.

Example:

```json
{
  "required_skills": [
    "Python",
    "FastAPI",
    "Docker"
  ],
  "preferred_skills": [
    "AWS"
  ],
  "minimum_experience": "3 years",
  "education": "Bachelor"
}
```

Why?

Because software compares structured data much more accurately than free text.

Both versions are stored:

- Original text
- Structured JSON

---

# 📄 Step 3 — Uploading Candidate CVs

The recruiter uploads multiple PDF resumes.

Example:

```
Ahmed.pdf

Ali.pdf

Sara.pdf
```

Every file is processed independently.

If one PDF fails, the remaining files continue processing.

---

# 🤖 Step 4 — Resume Parsing

Each resume follows this pipeline:

```
PDF

↓

Extract Text

↓

Claude

↓

Structured Candidate Profile
```

Example:

Original Resume:

```
Ahmed has worked as an AI Engineer...
```

Claude converts it into:

```json
{
  "name": "Ahmed",
  "current_title": "AI Engineer",
  "years_of_experience": "5",
  "skills": [
    "Python",
    "FastAPI",
    "TensorFlow"
  ]
}
```

Now every candidate has the exact same structure.

This makes comparison simple and consistent.

---

# 🧠 Step 5 — Generating Embeddings

The extracted candidate profile and job requirements are converted into vector embeddings.

Embeddings transform text into numerical vectors that represent semantic meaning.

Example:

```
Job Description

↓

Embedding Vector


Candidate Profile

↓

Embedding Vector
```

These vectors allow the system to understand meaning rather than exact keyword matching.

---

# 📊 Step 6 — Candidate Matching

The Matching Engine compares every candidate with the selected job.

The final score uses a hybrid approach.

```
Final Score

=

50%

Semantic Similarity

+

30%

Skill Matching

+

20%

Experience Matching
```

Example:

Job:

```
Python

Docker

AWS
```

Candidate:

```
Python

Docker
```

Skill Match:

```
2 / 3
```

Experience:

```
Required

3 Years

Candidate

5 Years
```

Semantic similarity measures how closely the overall candidate profile matches the job description.

Finally all values are combined into one Match Score.

---

# 🤖 Step 7 — AI Candidate Analysis

Ranking alone isn't enough.

The recruiter also needs explanations.

The backend sends:

- Job Requirements
- Candidate Profile
- Match Score

to Claude.

Claude returns:

- ATS Score
- Strengths
- Missing Skills
- Experience Gaps
- Recommendation
- Summary

Example:

```
Strengths

✔ Python

✔ FastAPI

✔ Machine Learning

Missing Skills

✖ AWS

Recommendation

Highly Recommended
```

This information is stored inside the Match table.

---

# 📈 Step 8 — Returning Results

The recruiter selects how many candidates they want.

Example:

```
Top K = 5
```

The backend sorts all candidates by Match Score.

Only the requested number is returned.

Example:

```
Rank 1

Ahmed

Match Score: 94%

ATS Score: 91%

Recommendation:
Highly Recommended
```

---

# 💬 Step 9 — Recruiter AI Chat

After viewing the results, the recruiter can ask AI questions.

Examples:

```
Why is Ahmed ranked first?

Compare Ahmed and Sara.

Should I interview this candidate?

What skills are missing?
```

The backend sends only:

- Job Description
- Candidate Profile
- Stored AI Analysis

to Claude.

Claude generates a human-readable explanation.

No ranking is recalculated during chat.

The chat only explains existing results.

---

# 🔐 Accounts & Roles

The system now has two kinds of accounts:

```
HR
    Creates jobs, reviews applicants, runs screening

Candidate
    Browses published jobs, applies, tracks their own applications
```

Sign-up is self-serve for candidates only:

```
POST /auth/register   → always creates a Candidate account
POST /auth/login       → returns a JWT access token
GET  /auth/me          → returns the signed-in user
```

HR accounts aren't created through the website. An admin provisions one from the backend container:

```bash
docker compose exec backend python -m app.scripts.create_hr_user \
  --email hr@company.com --full-name "Jane Recruiter"
```

Every request after login carries `Authorization: Bearer <token>`, and each route is restricted to
the role that should be able to call it — a candidate token can't touch HR-only routes, and vice versa.

---

# 📋 Job Management (HR)

A job is no longer just "posted once." It now has a lifecycle:

```
Draft
  │  POST /jobs           create it, Claude extracts requirements
  │  POST /jobs/generate   (optional) ask Claude to draft the description itself
  │  PATCH /jobs/{id}      keep editing while it's still a draft
  ▼
Published
  │  POST /jobs/{id}/publish     candidates can now see and apply to it
  ▼
Closed
     POST /jobs/{id}/close        stop accepting new applications
```

HR can also `GET /jobs` / `GET /jobs/{id}` to list or inspect a job at any stage, `DELETE /jobs/{id}`
to remove one, and `POST /jobs/{id}/unpublish` to pull a live posting back to draft.

---

# 🙋 Candidate Profile & Applications

Instead of a recruiter uploading every résumé, a candidate now manages their own:

```
GET   /candidates/me            view my profile
PATCH /candidates/me            edit my details
POST  /candidates/me/resume      upload/replace my résumé PDF
GET   /candidates/me/resume      download my résumé
```

Uploading a résumé runs it through the same Claude extraction pipeline described in Step 4, so the
candidate's structured profile (skills, experience, current title) stays in sync automatically.

From a published job, a candidate applies once:

```
POST /applications                  apply to a job
GET  /applications/me                see all of my applications
```

HR then reviews who applied and moves them through a status pipeline:

```
Applied → Screening → Shortlisted → Interview
                    ↘ Rejected
```

```
GET   /jobs/{id}/applications                    list everyone who applied
PATCH /applications/{id}/status                    move a candidate to a new status
GET   /applications/{id}/resume                    download their résumé
```

---

# 🧪 Screening Runs

The old one-shot `/analyze` call is now a persisted, re-runnable **screening run** per job, so HR can
trigger a fresh evaluation whenever new candidates apply and always look back at what a past run found:

```
POST /jobs/{id}/screening-runs               run matching + AI analysis over current applicants
GET  /jobs/{id}/screening-runs                 list every run for this job
GET  /jobs/{id}/screening-runs/latest          jump straight to the most recent one
GET  /jobs/{id}/screening-runs/{run_id}        a specific run, with all its results
GET  /jobs/{id}/screening-runs/{run_id}/results/{result_id}   one candidate's result in that run
```

Each run snapshots the scoring weights it used (semantic / skill / experience) and is marked
`running → completed` or `failed`, so historical runs stay interpretable even after the weights are
tuned later. Within a run, each candidate's AI analysis is recorded independently as `success` or
`failed` — one candidate's Claude call failing never invalidates the rest of the run.

---

# 📂 Backend Flow Summary

```
Receive Request

↓

Validate Input

↓

Store Data

↓

Extract Structured Information

↓

Generate Embeddings

↓

Calculate Match Score

↓

Generate AI Analysis

↓

Store Results

↓

Return Response
```

---

# 🖥️ Frontend Flow Summary

```
User Inputs Data

↓

API Request

↓

Loading

↓

Display Results

↓

Open Candidate Details

↓

Ask AI Questions
```

---

# 🐳 Docker

The project consists of three services.

```
Frontend

↓

Backend

↓

PostgreSQL
```

Everything starts with a single command:

```bash
docker compose up --build
```

Docker automatically:

- Starts PostgreSQL
- Starts FastAPI
- Starts Next.js
- Runs database migrations
- Connects all services together

---

# ✅ Technologies Used

## Frontend

- Next.js
- TypeScript
- Tailwind CSS

## Backend

- FastAPI
- SQLAlchemy
- Alembic
- Pydantic
- JWT-based authentication (HR / Candidate roles)

## Database

- PostgreSQL

## AI

- Claude (Extraction, Analysis, Chat)
- OpenAI Embeddings (Semantic Similarity)

## DevOps

- Docker
- Docker Compose

---

# 🎯 Final Workflow

```
Recruiter

↓

Create Job

↓

Paste Job Description

↓

Upload CVs

↓

Choose Top K

↓

Analyze

↓

Backend Extracts Data

↓

Generate Embeddings

↓

Rank Candidates

↓

Generate AI Analysis

↓

Save Results

↓

Display Results

↓

Recruiter Asks AI

↓

Claude Explains the Results
```
