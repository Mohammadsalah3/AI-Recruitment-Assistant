# End-to-end tests

Playwright tests that drive the real app in a browser: frontend, API, screening worker and
database. They cover sign-up and login (including silent session refresh and server-side logout),
the full hiring flow from both sides, and Quick match.

The backend runs with `LLM_PROVIDER=fake`, a deterministic stand-in for the AI providers
(`backend/app/services/fake_llm_service.py`), so the tests are free, offline and repeatable. Every
run creates its own accounts and jobs, so the suite can run against a database that already has data.

## Run locally

```powershell
# 1. Start the stack with the fake AI provider and no rate limits
docker compose -f docker-compose.yml -f docker-compose.e2e.yml up -d

# 2. Once: create the recruiter account the tests sign in as
docker compose exec backend python -m app.scripts.create_hr_user --email e2e-recruiter@example.com --full-name "E2E Recruiter" --password e2e-recruiter-password

# 3. Serve the frontend (a production build is faster and steadier than `npm run dev`)
cd frontend
npm run build
npx next start -p 3000

# 4. In another terminal, once: install the browser, then run the tests
npx playwright install chromium
npm run test:e2e
```

Afterwards, `docker compose up -d` switches the backend back to the real AI providers.

Settings (environment variables): `E2E_BASE_URL` (default `http://localhost:3000`), `E2E_API_URL`
(default `http://localhost:8000/api/v1`), `E2E_HR_EMAIL` and `E2E_HR_PASSWORD`.

On failure, Playwright keeps a screenshot and a trace in `test-results/`; open a trace with
`npx playwright show-trace <path-to-trace.zip>`.
