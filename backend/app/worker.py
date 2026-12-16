"""Background worker that processes queued screening runs.

Run with `python -m app.worker`. Several workers can run at once: each run is claimed with
SELECT ... FOR UPDATE SKIP LOCKED, so no run is processed twice. A run whose worker dies is picked up
again after SCREENING_STALE_AFTER_SECONDS without a heartbeat.
"""

import asyncio
import logging
import signal
import time

from app.core.config import settings
from app.database.session import AsyncSessionLocal
from app.services import screening_service

logger = logging.getLogger("app.worker")

_STALE_CHECK_INTERVAL_SECONDS = 60.0


async def process_available(stop: asyncio.Event) -> int:
    """Process queued runs until the queue is empty or a stop is requested. Returns runs processed."""
    processed = 0
    while not stop.is_set():
        async with AsyncSessionLocal() as db:
            run_id = await screening_service.claim_next_run(db)
            if run_id is None:
                return processed
            logger.info("Processing screening run %s", run_id)
            await screening_service.process_run(db, run_id)
            processed += 1
    return processed


async def run_worker(stop: asyncio.Event) -> None:
    logger.info("Screening worker started (poll every %ss)", settings.WORKER_POLL_SECONDS)
    last_stale_check = 0.0
    while not stop.is_set():
        try:
            if time.monotonic() - last_stale_check >= _STALE_CHECK_INTERVAL_SECONDS:
                async with AsyncSessionLocal() as db:
                    await screening_service.requeue_stale_runs(db)
                last_stale_check = time.monotonic()
            await process_available(stop)
        except Exception:
            # e.g. the database is briefly unavailable or migrations haven't run yet: keep going.
            logger.exception("Screening worker loop error; retrying")
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.WORKER_POLL_SECONDS)
        except TimeoutError:
            pass
    logger.info("Screening worker stopped")


async def _main() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    main_task = asyncio.current_task()

    def request_stop() -> None:
        # Stop between runs; a run in progress is cancelled and re-queued by process_run.
        stop.set()
        if main_task is not None:
            main_task.cancel()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, request_stop)
        except NotImplementedError:  # Windows event loops
            pass

    try:
        await run_worker(stop)
    except asyncio.CancelledError:
        logger.info("Screening worker shutting down")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(_main())
