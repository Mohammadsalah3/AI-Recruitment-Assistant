"""The queued screening flow: enqueue, claim, process, failure handling and stale-run recovery."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.screening import ScreeningRun, ScreeningRunStatus
from app.schemas.candidate import CandidateExtracted
from app.services import screening_service
from tests.test_screening import _apply, _auth, _create_and_publish_job, _create_hr, _login, _patch_all_ai


async def _setup_job_with_applicants(client, db_session, monkeypatch, prefix: str, count: int = 2) -> tuple[str, int]:
    await _create_hr(db_session, f"hr-{prefix}@example.com")
    token = await _login(client, f"hr-{prefix}@example.com")
    job_id = await _create_and_publish_job(client, token)
    _patch_all_ai(monkeypatch)
    for i in range(count):
        await _apply(
            client,
            db_session,
            monkeypatch,
            job_id,
            f"cand-{prefix}-{i}@example.com",
            CandidateExtracted(name=f"Cand {i}", skills=["Python"], years_of_experience="3 years"),
        )
    return token, job_id


async def test_post_queues_run_without_doing_ai_work(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    token, job_id = await _setup_job_with_applicants(client, db_session, monkeypatch, "queue")
    _, analysis_counter = _patch_all_ai(monkeypatch)

    response = await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 2}, headers=_auth(token))
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued"
    assert body["results"] == []
    assert body["progress_done"] == 0
    assert analysis_counter.call_count == 0  # nothing ran inside the request


async def test_second_request_while_queued_is_rejected(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    token, job_id = await _setup_job_with_applicants(client, db_session, monkeypatch, "dup")
    first = await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 1}, headers=_auth(token))
    assert first.status_code == 201
    second = await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 1}, headers=_auth(token))
    assert second.status_code == 409


async def test_worker_completes_run_with_progress(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    token, job_id = await _setup_job_with_applicants(client, db_session, monkeypatch, "progress", count=3)
    created = await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 3}, headers=_auth(token))

    run_id = await screening_service.claim_next_run(db_session)
    assert run_id == created.json()["id"]
    assert await screening_service.claim_next_run(db_session) is None  # nothing else queued

    await screening_service.process_run(db_session, run_id)
    run = (await client.get(f"/jobs/{job_id}/screening-runs/{run_id}", headers=_auth(token))).json()
    assert run["status"] == "completed"
    assert run["progress_done"] == 3
    assert [r["rank"] for r in run["results"]] == [1, 2, 3]
    assert run["started_at"] and run["completed_at"]


async def test_unexpected_error_marks_run_failed_not_stuck(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    token, job_id = await _setup_job_with_applicants(client, db_session, monkeypatch, "boom")
    await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 1}, headers=_auth(token))

    async def explode(*args, **kwargs):
        raise RuntimeError("database exploded")

    monkeypatch.setattr(screening_service, "_score_applications", explode)
    run_id = await screening_service.claim_next_run(db_session)
    await screening_service.process_run(db_session, run_id)

    run = (await client.get(f"/jobs/{job_id}/screening-runs/{run_id}", headers=_auth(token))).json()
    assert run["status"] == "failed"
    assert run["error_message"] == "Screening failed unexpectedly. Please try again."
    assert "exploded" not in run["error_message"]  # internals are logged, not shown

    # A failed run no longer blocks a new one.
    again = await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 1}, headers=_auth(token))
    assert again.status_code == 201


async def test_stale_running_run_is_requeued_then_failed_after_max_attempts(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    token, job_id = await _setup_job_with_applicants(client, db_session, monkeypatch, "stale")
    await client.post(f"/jobs/{job_id}/screening-runs", json={"top_k": 1}, headers=_auth(token))
    run_id = await screening_service.claim_next_run(db_session)

    # Simulate a worker that died mid-run: its heartbeat is older than the stale threshold.
    old = datetime.now(UTC) - timedelta(seconds=settings.SCREENING_STALE_AFTER_SECONDS + 60)
    run = await db_session.get(ScreeningRun, run_id)
    await db_session.execute(update(ScreeningRun).where(ScreeningRun.id == run_id).values(heartbeat_at=old))
    await db_session.commit()

    assert await screening_service.requeue_stale_runs(db_session) == 1
    await db_session.refresh(run)
    assert run.status == ScreeningRunStatus.QUEUED

    # Out of attempts: the next stale check fails it instead of retrying forever.
    await db_session.execute(
        update(ScreeningRun)
        .where(ScreeningRun.id == run_id)
        .values(status=ScreeningRunStatus.RUNNING, heartbeat_at=old, attempts=settings.SCREENING_MAX_ATTEMPTS)
    )
    await db_session.commit()
    assert await screening_service.requeue_stale_runs(db_session) == 1
    await db_session.refresh(run)
    assert run.status == ScreeningRunStatus.FAILED
    assert "abandoned" in run.error_message
