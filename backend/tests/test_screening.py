import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.schemas.candidate import CandidateExtracted
from app.schemas.screening import InterviewQuestions, ScreeningAnalysis
from app.services import candidate_service, screening_service
from app.services.auth_service import create_user
from app.services.llm_service import LLMExtractionError, llm_service

STRUCTURED_JOB_PAYLOAD = {
    "title": "Backend Developer",
    "description": "We are hiring a backend developer to join our platform team.",
    "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "required_experience": "3 years",
}


async def _create_hr(db_session: AsyncSession, email: str, password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name="HR Person", role=UserRole.HR)


async def _create_candidate(db_session: AsyncSession, email: str, full_name: str = "Candidate Person", password: str = "password123") -> None:
    await create_user(db_session, email=email, password=password, full_name=full_name, role=UserRole.CANDIDATE)


async def _login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _create_and_publish_job(client: AsyncClient, hr_token: str, **overrides) -> int:
    payload = {**STRUCTURED_JOB_PAYLOAD, **overrides}
    created = await client.post("/jobs", json=payload, headers=_auth(hr_token))
    assert created.status_code == 201, created.text
    job_id = created.json()["job_id"]
    published = await client.post(f"/jobs/{job_id}/publish", headers=_auth(hr_token))
    assert published.status_code == 200, published.text
    return job_id


def _patch_resume_pipeline(monkeypatch: pytest.MonkeyPatch, extracted: CandidateExtracted) -> None:
    def fake_extract_text(file_bytes: bytes) -> str:
        return "resume text"

    async def fake_extract_candidate_data(resume_text: str) -> CandidateExtracted:
        return extracted

    monkeypatch.setattr(candidate_service, "extract_text", fake_extract_text)
    monkeypatch.setattr(llm_service, "extract_candidate_data", fake_extract_candidate_data)


async def _give_candidate_a_resume(client: AsyncClient, token: str) -> None:
    response = await client.post(
        "/candidates/me/resume",
        files={"file": ("resume.pdf", b"%PDF-1.4 fake pdf bytes", "application/pdf")},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text


async def _apply(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    job_id: int,
    email: str,
    extracted: CandidateExtracted,
) -> tuple[int, str]:
    """Registers a candidate with the given extracted profile data and applies them to job_id.
    Returns (application_id, candidate_access_token)."""
    await _create_candidate(db_session, email, full_name=extracted.name or "Candidate")
    token = await _login(client, email)
    _patch_resume_pipeline(monkeypatch, extracted)
    await _give_candidate_a_resume(client, token)
    response = await client.post("/applications", json={"job_id": job_id}, headers=_auth(token))
    assert response.status_code == 201, response.text
    return response.json()["id"], token


class _ScreenOutcome:
    """The POST's status code with the run as it stands after the worker drained the queue."""

    def __init__(self, status_code: int, body: dict) -> None:
        self.status_code = status_code
        self._body = body
        self.text = str(body)

    def json(self) -> dict:
        return self._body


async def _process_queue(db_session: AsyncSession) -> None:
    """Do what app/worker.py does, inline: claim and process every queued run."""
    while (run_id := await screening_service.claim_next_run(db_session)) is not None:
        await screening_service.process_run(db_session, run_id)


async def _screen(client: AsyncClient, db_session: AsyncSession, job_id: int, top_k: int, token: str):
    created = await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": top_k}, headers=_auth(token))
    if created.status_code != 201:
        return created
    assert created.json()["status"] == "queued", created.text
    await _process_queue(db_session)
    detail = await client.get(f"/jobs/{job_id}/screening-runs/{created.json()['id']}", headers=_auth(token))
    assert detail.status_code == 200, detail.text
    return _ScreenOutcome(created.status_code, detail.json())


class _Counter:
    def __init__(self):
        self.call_count = 0
        self.calls: list = []


def _patch_embeddings_constant(monkeypatch: pytest.MonkeyPatch) -> _Counter:
    """All texts embed to the same vector, so semantic_score is always 100% -- isolates
    skill/experience differences in ranking tests."""
    counter = _Counter()

    async def fake_get_embeddings(texts: list[str]) -> list[list[float]]:
        counter.call_count += 1
        counter.calls.append(texts)
        return [[1.0, 0.0] for _ in texts]

    monkeypatch.setattr(llm_service, "get_embeddings", fake_get_embeddings)
    return counter


def _patch_ai_analysis(monkeypatch: pytest.MonkeyPatch, fail_for_name: str | None = None) -> _Counter:
    counter = _Counter()

    async def fake_generate_screening_analysis(
        job_requirements: dict, candidate_profile: dict, skill_analysis: dict, experience_analysis: dict, overall_score: float
    ) -> ScreeningAnalysis:
        counter.call_count += 1
        counter.calls.append(candidate_profile)
        if fail_for_name and candidate_profile.get("name") == fail_for_name:
            raise LLMExtractionError("The LLM provider returned an error while analyzing the screening analysis.")
        return ScreeningAnalysis(
            summary=f"Summary for {candidate_profile.get('name', '')}",
            recommendation="Recommended",
            strengths=skill_analysis["matched_required_skills"],
            missing_skills=skill_analysis["missing_required_skills"],
            relevant_experience="Some relevant experience.",
            concerns=[],
            match_reasons=["Matches required skills."],
        )

    async def fake_generate_interview_questions(
        job_requirements: dict, candidate_profile: dict, analysis: ScreeningAnalysis
    ) -> InterviewQuestions:
        return InterviewQuestions(
            questions=[f"Question {i} for {candidate_profile.get('name', '')}" for i in range(1, 6)]
        )

    monkeypatch.setattr(llm_service, "generate_screening_analysis", fake_generate_screening_analysis)
    monkeypatch.setattr(llm_service, "generate_interview_questions", fake_generate_interview_questions)
    return counter


def _patch_all_ai(monkeypatch: pytest.MonkeyPatch, fail_for_name: str | None = None) -> tuple[_Counter, _Counter]:
    embeddings_counter = _patch_embeddings_constant(monkeypatch)
    analysis_counter = _patch_ai_analysis(monkeypatch, fail_for_name=fail_for_name)
    return embeddings_counter, analysis_counter


# --- Auth / ownership -------------------------------------------------------------------


async def test_hr_can_run_screening_for_own_job(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-screen@example.com")
    hr_token = await _login(client, "hr-screen@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(client, db_session, monkeypatch, job_id, "cand-screen@example.com", CandidateExtracted(name="Alice", email="alice@example.com", skills=["Python", "FastAPI", "PostgreSQL"], years_of_experience="5 years"))

    response = await _screen(client, db_session, job_id, 1, hr_token)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["applicant_count"] == 1
    assert len(body["results"]) == 1
    result = body["results"][0]
    assert result["rank"] == 1
    assert result["ai_status"] == "success"
    assert result["ai_analysis"]["recommendation"] == "Recommended"
    assert result["interview_questions"]


async def test_hr_cannot_screen_another_hrs_job(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-owner-scr@example.com")
    owner_token = await _login(client, "hr-owner-scr@example.com")
    job_id = await _create_and_publish_job(client, owner_token)

    await _create_hr(db_session, "hr-outsider-scr@example.com")
    outsider_token = await _login(client, "hr-outsider-scr@example.com")

    response = await _screen(client, db_session, job_id, 1, outsider_token)
    assert response.status_code == 404


async def test_candidate_cannot_run_screening(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-noaccess@example.com")
    hr_token = await _login(client, "hr-noaccess@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    await _create_candidate(db_session, "cand-noaccess@example.com")
    cand_token = await _login(client, "cand-noaccess@example.com")

    response = await _screen(client, db_session, job_id, 1, cand_token)
    assert response.status_code == 403


async def test_candidate_cannot_access_screening_results(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-results-noaccess@example.com")
    hr_token = await _login(client, "hr-results-noaccess@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    await _create_candidate(db_session, "cand-results-noaccess@example.com")
    cand_token = await _login(client, "cand-results-noaccess@example.com")

    response = await client.get(f"/jobs/{job_id}/screening-runs/latest", headers=_auth(cand_token))
    assert response.status_code == 403


# --- Ranking -----------------------------------------------------------------------------


async def test_skill_matching_matched_and_missing(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-skills@example.com")
    hr_token = await _login(client, "hr-skills@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(
        client, db_session, monkeypatch, job_id, "cand-skills@example.com",
        CandidateExtracted(name="Bob", email="bob@example.com", skills=["Python", "FastAPI", "PostgreSQL", "Kubernetes"], years_of_experience="3 years"),
    )

    response = await _screen(client, db_session, job_id, 1, hr_token)
    assert response.status_code == 201, response.text
    skill_analysis = response.json()["results"][0]["skill_analysis"]
    assert sorted(skill_analysis["matched_required_skills"]) == ["fastapi", "postgresql", "python"]
    assert skill_analysis["missing_required_skills"] == ["docker"]
    assert skill_analysis["additional_skills"] == ["kubernetes"]


async def test_experience_score_reflects_years_ratio(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-exp@example.com")
    hr_token = await _login(client, "hr-exp@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(
        client, db_session, monkeypatch, job_id, "cand-exp@example.com",
        CandidateExtracted(name="Cara", email="cara@example.com", skills=[], years_of_experience="1 years"),
    )

    response = await _screen(client, db_session, job_id, 1, hr_token)
    result = response.json()["results"][0]
    assert result["experience_analysis"]["required_years"] == 3
    assert result["experience_analysis"]["candidate_years"] == 1
    assert result["experience_score"] == pytest.approx(100 / 3, abs=0.1)


async def test_overall_score_is_weighted_combination(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-overall@example.com")
    hr_token = await _login(client, "hr-overall@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)  # semantic_score pinned to 100%
    await _apply(
        client, db_session, monkeypatch, job_id, "cand-overall@example.com",
        CandidateExtracted(name="Dana", email="dana@example.com", skills=["Python", "FastAPI"], years_of_experience="3 years"),
    )

    response = await _screen(client, db_session, job_id, 1, hr_token)
    result = response.json()["results"][0]

    assert result["semantic_score"] == pytest.approx(100.0)
    # 2 of 4 required skills matched -> skill score 50%; experience 3/3 years -> 100%.
    assert result["skill_score"] == pytest.approx(50.0)
    assert result["experience_score"] == pytest.approx(100.0)
    expected_overall = 0.5 * 100 + 0.3 * 50 + 0.2 * 100
    assert result["overall_score"] == pytest.approx(expected_overall, abs=0.05)


async def test_ranking_order_reflects_scores(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-rank@example.com")
    hr_token = await _login(client, "hr-rank@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(
        client, db_session, monkeypatch, job_id, "cand-strong@example.com",
        CandidateExtracted(name="Strong Candidate", email="strong@example.com", skills=["Python", "FastAPI", "PostgreSQL", "Docker"], years_of_experience="5 years"),
    )
    await _apply(
        client, db_session, monkeypatch, job_id, "cand-weak@example.com",
        CandidateExtracted(name="Weak Candidate", email="weak@example.com", skills=[], years_of_experience="0 years"),
    )

    response = await _screen(client, db_session, job_id, 2, hr_token)
    results = response.json()["results"]
    assert [r["candidate_name"] for r in results] == ["Strong Candidate", "Weak Candidate"]
    assert results[0]["rank"] == 1 and results[1]["rank"] == 2
    assert results[0]["overall_score"] > results[1]["overall_score"]


async def test_top_k_cannot_exceed_applicant_count(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-topk@example.com")
    hr_token = await _login(client, "hr-topk@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(client, db_session, monkeypatch, job_id, "cand-topk@example.com", CandidateExtracted(name="Eve", email="eve@example.com"))

    response = await _screen(client, db_session, job_id, 5, hr_token)
    assert response.status_code == 400


async def test_zero_applicants_returns_400(client: AsyncClient, db_session: AsyncSession) -> None:
    await _create_hr(db_session, "hr-zero@example.com")
    hr_token = await _login(client, "hr-zero@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    response = await _screen(client, db_session, job_id, 1, hr_token)
    assert response.status_code == 400


# --- AI -----------------------------------------------------------------------------------


async def test_ai_failure_for_one_candidate_does_not_abort_run(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-partial@example.com")
    hr_token = await _login(client, "hr-partial@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_embeddings_constant(monkeypatch)
    _patch_ai_analysis(monkeypatch, fail_for_name="Flaky Candidate")
    await _apply(client, db_session, monkeypatch, job_id, "cand-ok@example.com", CandidateExtracted(name="OK Candidate", email="ok@example.com", skills=["Python"], years_of_experience="3 years"))
    await _apply(client, db_session, monkeypatch, job_id, "cand-flaky@example.com", CandidateExtracted(name="Flaky Candidate", email="flaky@example.com", skills=["Python"], years_of_experience="3 years"))

    response = await _screen(client, db_session, job_id, 2, hr_token)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "completed"
    by_name = {r["candidate_name"]: r for r in body["results"]}
    assert by_name["OK Candidate"]["ai_status"] == "success"
    assert by_name["OK Candidate"]["ai_analysis"] is not None
    assert by_name["Flaky Candidate"]["ai_status"] == "failed"
    assert by_name["Flaky Candidate"]["ai_analysis"] is None
    assert by_name["Flaky Candidate"]["ai_error"]
    # Scores are still computed by the deterministic ranking engine regardless of AI failure.
    assert by_name["Flaky Candidate"]["overall_score"] is not None


async def test_ai_analysis_only_called_for_top_k(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-perf@example.com")
    hr_token = await _login(client, "hr-perf@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_embeddings_constant(monkeypatch)
    analysis_counter = _patch_ai_analysis(monkeypatch)

    for i in range(3):
        await _apply(
            client, db_session, monkeypatch, job_id, f"cand-perf{i}@example.com",
            CandidateExtracted(name=f"Candidate {i}", email=f"cand{i}@example.com", skills=["Python"], years_of_experience="3 years"),
        )

    response = await _screen(client, db_session, job_id, 2, hr_token)
    assert response.status_code == 201, response.text
    assert len(response.json()["results"]) == 2
    assert analysis_counter.call_count == 2


async def test_interview_questions_are_grounded_in_candidate_profile(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-questions@example.com")
    hr_token = await _login(client, "hr-questions@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(
        client, db_session, monkeypatch, job_id, "cand-questions@example.com",
        CandidateExtracted(name="Grace", email="grace@example.com", skills=["Python"], years_of_experience="3 years"),
    )

    response = await _screen(client, db_session, job_id, 1, hr_token)
    questions = response.json()["results"][0]["interview_questions"]
    assert len(questions) == 5
    assert all("Grace" in q for q in questions)


def test_screening_analysis_schema_rejects_invalid_recommendation() -> None:
    with pytest.raises(ValidationError):
        ScreeningAnalysis(
            summary="x",
            recommendation="Definitely Not A Real Recommendation",
            strengths=[],
            missing_skills=[],
            relevant_experience="",
            concerns=[],
            match_reasons=[],
        )


def test_screening_analysis_schema_accepts_valid_payload() -> None:
    analysis = ScreeningAnalysis(
        summary="Strong candidate.",
        recommendation="Strongly Recommended",
        strengths=["Python"],
        missing_skills=["Docker"],
        relevant_experience="3 years building APIs.",
        concerns=[],
        match_reasons=["Matches all required skills."],
    )
    assert analysis.recommendation == "Strongly Recommended"


# --- Workflow ------------------------------------------------------------------------------


async def test_rerun_creates_new_run_without_deleting_previous(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-rerun@example.com")
    hr_token = await _login(client, "hr-rerun@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(client, db_session, monkeypatch, job_id, "cand-rerun@example.com", CandidateExtracted(name="Rerun Candidate", email="rerun@example.com", skills=["Python"], years_of_experience="3 years"))

    first = await _screen(client, db_session, job_id, 1, hr_token)
    second = await _screen(client, db_session, job_id, 1, hr_token)
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]

    runs = await client.get(f"/jobs/{job_id}/screening-runs", headers=_auth(hr_token))
    assert runs.status_code == 200
    assert len(runs.json()) == 2

    latest = await client.get(f"/jobs/{job_id}/screening-runs/latest", headers=_auth(hr_token))
    assert latest.json()["id"] == second.json()["id"]

    first_run_detail = await client.get(f"/jobs/{job_id}/screening-runs/{first.json()['id']}", headers=_auth(hr_token))
    assert first_run_detail.status_code == 200
    assert len(first_run_detail.json()["results"]) == 1


async def test_new_applicant_only_appears_after_rerun(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-newapp@example.com")
    hr_token = await _login(client, "hr-newapp@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    _patch_all_ai(monkeypatch)
    await _apply(client, db_session, monkeypatch, job_id, "cand-first@example.com", CandidateExtracted(name="First Candidate", email="first@example.com", skills=["Python"], years_of_experience="3 years"))

    first_run = await _screen(client, db_session, job_id, 1, hr_token)
    assert first_run.json()["applicant_count"] == 1

    await _apply(client, db_session, monkeypatch, job_id, "cand-second@example.com", CandidateExtracted(name="Second Candidate", email="second@example.com", skills=["Python"], years_of_experience="3 years"))

    latest = await client.get(f"/jobs/{job_id}/screening-runs/latest", headers=_auth(hr_token))
    assert latest.json()["applicant_count"] == 1  # stale until rerun

    second_run = await _screen(client, db_session, job_id, 2, hr_token)
    assert second_run.json()["applicant_count"] == 2


# --- Performance -----------------------------------------------------------------------------


async def test_embeddings_not_regenerated_on_immediate_rerun(client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    await _create_hr(db_session, "hr-embedcache@example.com")
    hr_token = await _login(client, "hr-embedcache@example.com")
    job_id = await _create_and_publish_job(client, hr_token)

    embeddings_counter = _patch_embeddings_constant(monkeypatch)
    _patch_ai_analysis(monkeypatch)
    await _apply(client, db_session, monkeypatch, job_id, "cand-cache@example.com", CandidateExtracted(name="Cache Candidate", email="cache@example.com", skills=["Python"], years_of_experience="3 years"))

    first = await _screen(client, db_session, job_id, 1, hr_token)
    assert first.status_code == 201, first.text
    assert embeddings_counter.call_count == 1

    second = await _screen(client, db_session, job_id, 1, hr_token)
    assert second.status_code == 201, second.text
    assert embeddings_counter.call_count == 1  # cache hit -- no new embedding call
