"""Worker process for Redis-backed ingestion jobs."""

from __future__ import annotations

import argparse
import time

from api.database import SessionLocal, create_app_tables
from api.jobs import mark_stale_running_ingestion_jobs_failed, process_ingestion_job
from api.models import IngestionJob
from api.queue import acknowledge_ingestion_message, dequeue_ingestion_message


def run_worker(*, once: bool = False, idle_sleep_seconds: float = 1.0) -> None:
    """Consume ingestion jobs from Redis and process them."""
    create_app_tables()
    with SessionLocal() as db:
        mark_stale_running_ingestion_jobs_failed(db=db)

    while True:
        message = dequeue_ingestion_message(timeout_seconds=5)
        if message is None:
            with SessionLocal() as db:
                mark_stale_running_ingestion_jobs_failed(db=db)
            if once:
                return
            time.sleep(idle_sleep_seconds)
            continue

        with SessionLocal() as db:
            try:
                process_ingestion_job(message.job_id, db)
            except Exception:
                job = db.get(IngestionJob, message.job_id)
                if job is None or job.status != "failed":
                    raise
            acknowledge_ingestion_message(message.stream_id)

        if once:
            return


def main() -> None:
    """Run the ingestion worker CLI."""
    parser = argparse.ArgumentParser(description="Run the automotive ingestion worker.")
    parser.add_argument("--once", action="store_true", help="Process at most one job and exit.")
    args = parser.parse_args()
    run_worker(once=args.once)


if __name__ == "__main__":
    main()
