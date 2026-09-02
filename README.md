# AI Recruitment Assistant

An AI-powered recruitment dashboard: paste a job description, upload candidate CVs (PDF), and get AI-ranked
candidates with ATS scoring, strengths/gaps analysis, and a chat interface for asking follow-up questions
about candidates.

**Stack:** FastAPI (Python 3.12) + SQLAlchemy + Alembic + PostgreSQL on the backend, Next.js (App Router) +
TypeScript + Tailwind CSS on the frontend, orchestrated with Docker Compose. LLM calls use Anthropic Claude
(structured extraction/analysis/chat) and OpenAI (text embeddings for semantic similarity).

---

## Table of Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [Running the App](#running-the-app)
- [API Documentation](#api-documentation)
- [Error Handling](#error-handling)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)

---

## Architecture

```
┌─────────────┐      REST/JSON      ┌─────────────┐      SQL      ┌──────────────┐
│  Next.js    │ ──────────────────► │  FastAPI    │ ────────────► │  PostgreSQL  │
│  frontend   │ ◄────────────────── │  backend    │ ◄──────────── │  db          │
│  :3000      │                     │  :8000      │               │  :5432       │
└─────────────┘                     └──────┬──────┘               └──────────────┘
                                            │
                                            ▼
                                  ┌────────────────────┐
                                  │ Anthropic Claude    │  structured extraction,
                                  │ (extraction/chat)   │  candidate analysis, chat
                                  ├────────────────────┤
                                  │ OpenAI Embeddings    │  semantic similarity
                                  │ (text-embedding-3)   │  for candidate ranking
                                  └────────────────────┘
```

**Pipeline:** Job description → Claude extracts structured requirements → CVs uploaded → Claude extracts
structured candidate profiles → OpenAI embeddings + skill/experience heuristics rank candidates → Claude
generates a hiring analysis (ATS score, strengths, gaps, recommendation) for the top-K → results are
persisted and served to the dashboard → recruiter can ask Claude follow-up questions grounded in that data.

## Prerequisites

- [Docker](https://www.docker.com/) and Docker Compose (bundled with Docker Desktop) — for the primary,
  recommended setup.
- An [Anthropic API key](https://console.anthropic.com/) — powers job/resume extraction, candidate analysis,
  and chat.
- An [OpenAI API key](https://platform.openai.com/) — powers embedding-based semantic similarity in ranking.
- (Optional, for local non-Docker development) Node.js 20+ and Python 3.12+.

The app **runs and degrades gracefully without either key** (see [Error Handling](#error-handling)), but a
real demo needs both.

## Installation

```bash
git clone <this-repo>
cd "AI Recruitment Assistant"

# Copy environment templates and fill in your API keys
cp .env.example .env
cp backend/.env.example backend/.env
```

Edit `.env` (used by `docker-compose.yml`) and set:

```
APP_ANTHROPIC_API_KEY=sk-ant-...
APP_OPENAI_API_KEY=sk-...
```

That's it for Docker — `docker-compose.yml` passes these through to the backend container. The
`backend/.env` copy is only needed if you run the backend outside Docker (see
[Troubleshooting](#running-a-single-service-outside-docker)).

> **Why `APP_`-prefixed and not the plain `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` names?** Docker Compose's
> `${VAR}` substitution in `docker-compose.yml` prefers a real shell/OS environment variable over whatever
> is in `.env`. If your machine already has `ANTHROPIC_API_KEY` set globally (common — it's the standard
> variable name the Anthropic SDK/CLI itself looks for), that value silently wins over anything you put in
> this project's `.env`, with no error — it just quietly uses the wrong key. The `APP_` prefix sidesteps
> that entirely. See [Troubleshooting](#troubleshooting) if you still hit this.

## Environment Variables

Reference: [`.env.example`](.env.example) (compose-level), [`backend/.env.example`](backend/.env.example),
[`frontend/.env.example`](frontend/.env.example).

| Variable | Where | Default | Purpose |
|---|---|---|---|
| `APP_ANTHROPIC_API_KEY` | root `.env` | *(empty)* | Claude access — job/resume extraction, candidate analysis, chat |
| `APP_ANTHROPIC_MODEL` | root `.env` | `claude-sonnet-5` | Claude model to use |
| `APP_OPENAI_API_KEY` | root `.env` | *(empty)* | OpenAI access — embeddings for semantic candidate ranking |
| `APP_OPENAI_EMBEDDING_MODEL` | root `.env` | `text-embedding-3-small` | Embedding model |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | root `.env` | `postgres` / `postgres` / `recruitment_assistant` | Database credentials |
| `POSTGRES_PORT` / `BACKEND_PORT` / `FRONTEND_PORT` | root `.env` | `5432` / `8000` / `3000` | Host port overrides |
| `NEXT_PUBLIC_API_URL` | `frontend/.env.example` | `http://localhost:8000/api/v1` | Base URL the frontend calls |

All variables have working defaults baked into `docker-compose.yml` except the two API keys, which are
required for the AI features to produce real results. Note the `APP_` prefix is only a root-`.env`/Compose
convention — inside the containers, and in `backend/.env` for non-Docker runs, the app itself still reads
the plain `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / etc. names (`docker-compose.yml` maps one to the other).

## Running the App

```bash
docker compose up --build
```

This builds and starts all three required services:

| Service | Container | URL |
|---|---|---|
| `frontend` | Next.js (production build) | http://localhost:3000 |
| `backend` | FastAPI + Uvicorn | http://localhost:8000 |
| `db` | PostgreSQL 16 | localhost:5432 |

The backend automatically runs Alembic migrations on startup (see `backend/entrypoint.sh`), so a completely
fresh `docker compose up --build` — no existing database volume — works with no manual migration step.

Interactive API docs: **http://localhost:8000/docs** (Swagger) or **http://localhost:8000/redoc**.

To stop: `docker compose down` (add `-v` to also wipe the database volume).

### Frontend-only local development

The frontend can also run directly against the Dockerized backend:

```bash
cd frontend
npm install
npm run dev
```

Requires `backend` + `db` already running via `docker compose up -d backend db`.

## API Documentation

All routes are prefixed with `/api/v1`. Full interactive schema at `/docs`.

### Authentication

Every route below except `GET /health` and the `/auth/*` routes themselves requires a
`Authorization: Bearer <token>` header, and is restricted to the **HR** role (candidate-facing
functionality doesn't exist yet). Missing/invalid tokens get `401`; a valid token with the wrong role gets `403`.

- `POST /auth/register` — `{ "email", "password", "full_name" }` → always creates a **candidate** account.
  There's no `role` field; self-registration can't grant HR access.
- `POST /auth/login` — `{ "email", "password" }` → `{ "access_token", "token_type", "user" }`.
- `GET /auth/me` — returns the authenticated user (any role).

**Creating an HR account:** HR accounts aren't self-serve. Provision one from the backend container:
```bash
docker compose exec backend python -m app.scripts.create_hr_user --email hr@company.com --full-name "Jane Recruiter"
```
(omit `--password` to be prompted for one, or pass `--password ...` directly).

### `POST /jobs`
Store a job description and extract structured requirements via Claude.

```json
// Request
{ "title": "AI Engineer", "description": "Full job description text..." }

// 201 Response
{ "job_id": 1, "job_title": "AI Engineer", "message": "Job description analyzed successfully." }
```
The description is stored byte-for-byte as submitted. If Claude extraction fails, the job is still saved
and a `502` is returned naming the `job_id` so the client can retry analysis later.

### `POST /candidates/upload`
Upload one or more PDF résumés (`multipart/form-data`, field name `files`, repeatable). Each file is
processed independently — one failure doesn't block the others.

```json
// 200 Response
{
  "results": [
    { "filename": "alice.pdf", "status": "success", "message": "Resume processed successfully.", "candidate_id": 5, "name": "Alice Strong" },
    { "filename": "notes.txt", "status": "error", "message": "Only PDF files are supported.", "candidate_id": null, "name": null }
  ]
}
```

### `POST /jobs/{job_id}/match`
Runs the ranking engine (50% semantic similarity + 30% skill match + 20% experience match) against every
candidate in the system, persists `Match` rows, and returns the ranked list (optionally limited via
`?limit=`).

### `POST /jobs/{job_id}/analyze`
Generates an AI hiring analysis (ATS score, strengths, missing skills, experience gaps, recommendation,
summary) for the top matches of a job that's already been through `/match` (optionally limited via
`?limit=`).

### `POST /analyze`
The main orchestration endpoint: runs matching + AI analysis in one call and returns only the top-K.

```json
// Request
{ "job_id": 1, "top_k": 5 }

// 200 Response
{
  "job_id": 1,
  "job_title": "AI Engineer",
  "total_candidates": 35,
  "top_candidates": [
    {
      "candidate_id": 5, "candidate_name": "Alice Strong", "ranking": 1,
      "match_score": 92.5, "ats_score": 90,
      "analysis": {
        "ats_score": 90, "strengths": ["Python", "FastAPI"], "missing_skills": ["AWS"],
        "experience_gaps": [], "recommendation": "Strongly Recommended",
        "summary": "Excellent fit with all required skills..."
      }
    }
  ]
}
```
`top_k` accepts 1–50 (default 3).

### `GET /results/{job_id}`
Read-only: returns previously computed results for a job (no LLM calls). Optional `?limit=`.

```json
{
  "job_id": 1, "job_title": "AI Engineer", "total_candidates": 35,
  "candidates": [
    {
      "candidate_id": 5, "rank": 1, "name": "Alice Strong", "current_title": "Senior ML Engineer",
      "years_of_experience": "5 years", "match_score": 92.5, "ats_score": 90,
      "strengths": ["Python", "PyTorch"], "gaps": ["AWS"],
      "recommendation": "Strongly Recommended", "summary": "Excellent fit..."
    }
  ]
}
```

### `POST /chat`
Ask a question grounded only in a job's description, a candidate's profile, and their match analysis.
Omit `candidate_id` to ground the answer on **all** candidates matched to the job (for comparison
questions).

```json
// Request
{ "job_id": 1, "candidate_id": 5, "question": "Why is this candidate ranked first?" }

// 200 Response
{ "answer": "Alice ranks first because..." }
```

## Error Handling

The API uses HTTP status codes consistently so the frontend can react appropriately:

| Status | Meaning | Example |
|---|---|---|
| `422` | Request failed schema validation (Pydantic) | empty job title, `top_k` out of 1–50 range, malformed JSON |
| `400` | Valid request, invalid business state | matching a job that hasn't been analyzed yet; chatting about a candidate never matched to that job |
| `404` | Referenced resource doesn't exist | unknown `job_id` / bad route param |
| `502` | An upstream AI provider (Claude/OpenAI) failed | missing/invalid API key, provider outage, rate limit |

**Graceful degradation is a deliberate design choice, not an afterthought:**
- If `OPENAI_API_KEY` is missing/invalid, ranking automatically falls back to a local token-overlap
  similarity heuristic instead of failing — candidates still get ranked, just less precisely.
- Batch operations (`/candidates/upload`, the analysis step of `/jobs/{id}/analyze`) isolate failures
  per item — one bad PDF or one failed LLM call never aborts the rest of the batch.
- A job's description is durably stored *before* the Claude extraction call, so a `502` from a flaky LLM
  provider never loses the recruiter's input.
- The frontend surfaces the backend's actual error message in a banner (or a chat bubble, in the chat UI)
  rather than a generic failure — see `frontend/src/services/api.ts`'s `ApiError`.

## Testing

```bash
docker compose exec backend pytest -v
```

Automated coverage is intentionally minimal (a database-connectivity test) — this project was built and
verified turn-by-turn with extensive manual/scripted end-to-end testing of every endpoint (validation,
not-found, business-rule, and upstream-failure paths) plus a headless-browser pass through all four frontend
pages. See the description of each feature's implementation for what was specifically verified.

To exercise the full stack manually:
```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{"title":"AI Engineer","description":"We need a Python/PyTorch engineer with 3+ years experience."}'
```

## Project Structure

```
├── docker-compose.yml
├── .env.example                  # compose-level overrides + API keys
├── backend/
│   ├── entrypoint.sh              # runs `alembic upgrade head` before starting uvicorn
│   ├── alembic/                   # DB migrations
│   ├── app/
│   │   ├── api/                   # route handlers (jobs, candidates, analyze, results, chat, health)
│   │   ├── core/config.py         # settings (env-driven)
│   │   ├── database/session.py    # async SQLAlchemy engine/session
│   │   ├── models/                # Job, Candidate, Match ORM models
│   │   ├── schemas/                # Pydantic request/response schemas
│   │   └── services/               # business logic: job/candidate/matching/analysis/chat/llm services
│   └── tests/
└── frontend/
    └── src/
        ├── app/                    # Home, /results/[jobId], /chat/[jobId]
        ├── components/             # CandidateCard, ScoreBadge, ChatBox, UploadForm, etc.
        ├── services/api.ts         # typed fetch layer + ApiError
        └── types/                  # TypeScript types mirroring backend schemas
```

## Troubleshooting

**"Job stored, but requirement extraction failed" / chat returns 502** — first check
`docker compose logs backend` for the *actual* provider error (401 invalid key, 404 unknown model, etc.),
then see the two entries below before assuming your key itself is bad.

**I set `APP_ANTHROPIC_API_KEY` in `.env` but the backend is still using some other key** — confirm what
the *container* actually received, not just what's in the file:
```bash
docker compose exec backend python -c "from app.core.config import settings; k=settings.ANTHROPIC_API_KEY; print(len(k), k[:12], k[-6:])"
```
If that doesn't match your `.env`, you likely have `ANTHROPIC_API_KEY` (unprefixed) set as a real OS
environment variable already — check with `echo $ANTHROPIC_API_KEY` (bash) or
`[System.Environment]::GetEnvironmentVariable("ANTHROPIC_API_KEY","User")` (PowerShell). Because
`docker-compose.yml` reads from the `APP_`-prefixed name specifically to avoid this, that shouldn't happen
— but if you edited the compose file back to the unprefixed names, this is why. Also remember: **editing
`.env` alone does nothing to an already-running container** — env vars are baked in at container creation,
not hot-reloaded like code. Run `docker compose up -d --force-recreate backend` after any `.env` change.

**Candidate ranking looks unranked / identical scores** — check `APP_OPENAI_API_KEY`; without it, ranking
uses the token-overlap fallback (still functional, less accurate). The response's
`analysis.semantic_similarity_method` field tells you which was used (`"embedding"` vs
`"fallback_token_overlap"`).

**`relation "jobs" does not exist`** — you're on an image built before the `entrypoint.sh` migration fix;
rebuild with `docker compose up --build`.

**Port already in use** — override via `.env` (`BACKEND_PORT`, `FRONTEND_PORT`, `POSTGRES_PORT`).

### Running a single service outside Docker

```bash
# Backend
cd backend
pip install -r requirements.txt
cp .env.example .env   # then set DATABASE_URL to point at a reachable Postgres
alembic upgrade head
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```
