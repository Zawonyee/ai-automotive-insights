"""Ingestion job service functions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.ingestion import MAX_UPLOAD_BYTES, ingest_stored_file, store_upload_content
from api.models import IngestionJob, IngestionJobEvent, IngestionJobFile
from api.queue import enqueue_ingestion_job
from api.schemas import (
    IngestionJobEventPublic,
    IngestionJobFilePublic,
    IngestionJobPublic,
    UploadSummary,
)


async def create_ingestion_job(
    *,
    files: list[UploadFile],
    project_id: str,
    db: Session,
) -> tuple[IngestionJobPublic, list[UploadSummary]]:
    """Store upload files, create a DB job, and enqueue it in Redis."""
    job = IngestionJob(project_id=project_id, total_files=len(files), status="queued")
    db.add(job)
    db.flush()

    summaries: list[UploadSummary] = []
    for file in files:
        content = await file.read()
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError(f"{file.filename} exceeds 20MB upload limit")

        filename, stored_path = store_upload_content(file.filename or "unnamed", content, project_id=project_id)
        content_type = file.content_type or "application/octet-stream"
        db.add(
            IngestionJobFile(
                job_id=job.id,
                filename=filename,
                content_type=content_type,
                stored_path=str(stored_path.as_posix()),
                size_bytes=len(content),
            )
        )
        summaries.append(
            UploadSummary(
                filename=filename,
                content_type=content_type,
                size_bytes=len(content),
                status="accepted",
                stored_path=str(stored_path.as_posix()),
            )
        )

    record_job_event(
        job_id=job.id,
        db=db,
        event_type="job_created",
        message=f"Accepted {len(summaries)} file(s) for background ingestion",
    )
    db.commit()
    enqueue_ingestion_job(job.id)
    record_job_event(
        job_id=job.id,
        db=db,
        event_type="job_enqueued",
        message="Queued ingestion job in Redis",
    )
    db.commit()
    db.refresh(job)
    return public_job(job), summaries


def get_ingestion_job_for_project(
    *,
    job_id: str,
    project_id: str,
    db: Session,
) -> IngestionJob | None:
    """Fetch a job by id while preserving project isolation."""
    return db.scalar(
        select(IngestionJob).where(
            IngestionJob.id == job_id,
            IngestionJob.project_id == project_id,
        )
    )


def list_ingestion_jobs_for_project(
    *,
    project_id: str,
    db: Session,
    limit: int = 20,
) -> list[IngestionJobPublic]:
    """Return recent ingestion jobs for one project."""
    jobs = db.scalars(
        select(IngestionJob)
        .where(IngestionJob.project_id == project_id)
        .order_by(IngestionJob.created_at.desc())
        .limit(limit)
    ).all()
    return [public_job(job) for job in jobs]


def record_job_event(
    *,
    job_id: str,
    db: Session,
    event_type: str,
    message: str,
    level: str = "info",
    filename: str | None = None,
) -> IngestionJobEvent:
    """Append one ingestion job lifecycle event."""
    event = IngestionJobEvent(
        job_id=job_id,
        event_type=event_type,
        level=level,
        message=message,
        filename=filename,
    )
    db.add(event)
    return event


def list_ingestion_job_events_for_project(
    *,
    job_id: str,
    project_id: str,
    db: Session,
    limit: int = 50,
) -> list[IngestionJobEventPublic] | None:
    """Return recent events for a project-owned ingestion job."""
    job = get_ingestion_job_for_project(job_id=job_id, project_id=project_id, db=db)
    if job is None:
        return None
    events = db.scalars(
        select(IngestionJobEvent)
        .where(IngestionJobEvent.job_id == job_id)
        .order_by(IngestionJobEvent.created_at.desc())
        .limit(limit)
    ).all()
    return [public_job_event(event) for event in reversed(events)]


def public_job(job: IngestionJob) -> IngestionJobPublic:
    """Convert an ingestion job ORM row into API schema."""
    return IngestionJobPublic(
        id=job.id,
        project_id=job.project_id,
        status=job.status,
        total_files=job.total_files,
        processed_files=job.processed_files,
        filenames=[job_file.filename for job_file in job.files],
        error_message=job.error_message,
        created_at=job.created_at.isoformat(),
        started_at=job.started_at.isoformat() if job.started_at else None,
        finished_at=job.finished_at.isoformat() if job.finished_at else None,
        file_details=[public_job_file(job_file) for job_file in job.files],
    )


def public_job_file(job_file: IngestionJobFile) -> IngestionJobFilePublic:
    """Convert one job file ORM row into API schema."""
    return IngestionJobFilePublic(
        id=job_file.id,
        filename=job_file.filename,
        content_type=job_file.content_type,
        size_bytes=job_file.size_bytes,
        status=job_file.status,
        error_message=job_file.error_message,
        created_at=job_file.created_at.isoformat(),
    )


def public_job_event(event: IngestionJobEvent) -> IngestionJobEventPublic:
    """Convert one job event ORM row into API schema."""
    return IngestionJobEventPublic(
        id=event.id,
        job_id=event.job_id,
        event_type=event.event_type,
        level=event.level,
        message=event.message,
        filename=event.filename,
        created_at=event.created_at.isoformat(),
    )


def retry_failed_ingestion_job(
    *,
    job_id: str,
    project_id: str,
    db: Session,
) -> IngestionJob | None:
    """Requeue failed files for a project-owned ingestion job."""
    job = get_ingestion_job_for_project(job_id=job_id, project_id=project_id, db=db)
    if job is None:
        return None

    failed_files = [job_file for job_file in job.files if job_file.status == "failed"]
    if not failed_files:
        return job

    for job_file in failed_files:
        job_file.status = "queued"
        job_file.error_message = None

    job.status = "queued"
    job.processed_files = sum(1 for job_file in job.files if job_file.status == "parsed")
    job.error_message = None
    job.finished_at = None
    record_job_event(
        job_id=job.id,
        db=db,
        event_type="job_retried",
        message=f"Requeued {len(failed_files)} failed file(s)",
    )
    db.commit()

    enqueue_ingestion_job(job.id)
    db.refresh(job)
    return job


def mark_stale_running_ingestion_jobs_failed(
    *,
    db: Session,
    stale_after_seconds: int = 3600,
) -> int:
    """Mark abandoned running jobs as failed so users can retry them."""
    cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    stale_jobs = db.scalars(
        select(IngestionJob)
        .where(
            IngestionJob.status == "running",
            IngestionJob.started_at.is_not(None),
            IngestionJob.started_at < cutoff,
        )
        .order_by(IngestionJob.started_at.asc())
    ).all()

    for job in stale_jobs:
        job.status = "failed"
        job.error_message = "Worker timed out before finishing this ingestion job"
        job.finished_at = datetime.now(UTC)
        for job_file in job.files:
            if job_file.status == "running":
                job_file.status = "failed"
                job_file.error_message = job.error_message
                record_job_event(
                    job_id=job.id,
                    db=db,
                    event_type="file_timeout",
                    level="warning",
                    message=job.error_message,
                    filename=job_file.filename,
                )
        record_job_event(
            job_id=job.id,
            db=db,
            event_type="job_timeout",
            level="warning",
            message=job.error_message,
        )

    if stale_jobs:
        db.commit()
    return len(stale_jobs)


def process_ingestion_job(job_id: str, db: Session) -> None:
    """Process one queued ingestion job inside a worker-owned DB session."""
    job = db.get(IngestionJob, job_id)
    if job is None:
        return
    if job.status in {"completed", "failed"}:
        return

    files = db.scalars(
        select(IngestionJobFile)
        .where(IngestionJobFile.job_id == job.id)
        .order_by(IngestionJobFile.created_at.asc())
    ).all()
    pending_files = [job_file for job_file in files if job_file.status in {"queued", "running"}]

    job.status = "running"
    job.started_at = datetime.now(UTC)
    job.error_message = None
    job.processed_files = len(files) - len(pending_files)
    record_job_event(
        job_id=job.id,
        db=db,
        event_type="job_started",
        message=f"Worker started ingestion with {len(pending_files)} pending file(s)",
    )
    db.commit()

    for job_file in pending_files:
        try:
            job_file.status = "running"
            job_file.error_message = None
            record_job_event(
                job_id=job.id,
                db=db,
                event_type="file_started",
                message="Started parsing file",
                filename=job_file.filename,
            )
            db.commit()
            summary = ingest_stored_file(
                filename=job_file.filename,
                content_type=job_file.content_type,
                stored_path=Path(job_file.stored_path),
                project_id=job.project_id,
                db=db,
            )
            job_file.status = "parsed"
            job.processed_files += 1
            event_type = "file_deduplicated" if summary.duplicate_of_document_id else "file_parsed"
            message = (
                "Reused existing knowledge document"
                if summary.duplicate_of_document_id
                else "Parsed file into knowledge chunks"
            )
            record_job_event(
                job_id=job.id,
                db=db,
                event_type=event_type,
                message=message,
                filename=job_file.filename,
            )
            db.commit()
        except Exception as exc:
            error_message = str(exc)
            job_file.status = "failed"
            job_file.error_message = error_message
            job.status = "failed"
            job.error_message = error_message
            job.finished_at = datetime.now(UTC)
            record_job_event(
                job_id=job.id,
                db=db,
                event_type="file_failed",
                level="error",
                message=error_message,
                filename=job_file.filename,
            )
            record_job_event(
                job_id=job.id,
                db=db,
                event_type="job_failed",
                level="error",
                message=error_message,
            )
            db.commit()
            raise

    job.status = "completed"
    job.finished_at = datetime.now(UTC)
    record_job_event(
        job_id=job.id,
        db=db,
        event_type="job_completed",
        message=f"Completed ingestion for {job.processed_files}/{job.total_files} file(s)",
    )
    db.commit()
