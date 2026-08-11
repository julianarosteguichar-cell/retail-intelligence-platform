"""Persistent lifecycle management for pipeline executions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.engine import Engine

from retail_intelligence.migrations import migrate_database
from retail_intelligence.models import PipelineRun

FINAL_STATUSES = {"success", "partial_success", "failed"}


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def start_run(engine: Engine, source: str, process_version: str) -> str:
    migrate_database(engine)
    run_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(PipelineRun.__table__.insert().values(
            run_id=run_id, started_at=utc_now(), status="running", source=source,
            process_version=process_version, received=0, normalized=0, inserted=0,
            duplicates_skipped=0, rejected=0, requests_made=0, pages_processed=0,
        ))
    return run_id


def finish_run(engine: Engine, run_id: str, status: str, metrics: dict[str, int], error_message: str | None = None) -> None:
    if status not in FINAL_STATUSES:
        raise ValueError(f"Invalid final run status: {status}")
    now = utc_now()
    with engine.begin() as connection:
        started = connection.execute(select(PipelineRun.started_at).where(PipelineRun.run_id == run_id)).scalar_one()
        connection.execute(update(PipelineRun).where(PipelineRun.run_id == run_id).values(
            finished_at=now, duration_seconds=max((now - started).total_seconds(), 0), status=status,
            received=int(metrics.get("received", 0)), inserted=int(metrics.get("inserted", 0)),
            duplicates_skipped=int(metrics.get("duplicates_skipped", 0)), rejected=int(metrics.get("rejected", 0)),
            normalized=int(metrics.get("normalized", 0)), requests_made=int(metrics.get("requests_made", 0)),
            pages_processed=int(metrics.get("pages_processed", 0)),
            error_message=error_message,
        ))


def fail_stale_running_runs(engine: Engine, stale_after_minutes: int = 1440, message: str = "Interrupted before completion") -> int:
    now = utc_now()
    cutoff = now - timedelta(minutes=stale_after_minutes)
    with engine.begin() as connection:
        rows = connection.execute(select(PipelineRun.run_id, PipelineRun.started_at).where(
            PipelineRun.status == "running", PipelineRun.started_at <= cutoff
        )).all()
        for run_id, started in rows:
            connection.execute(update(PipelineRun).where(PipelineRun.run_id == run_id).values(
                status="failed", finished_at=now, duration_seconds=max((now - started).total_seconds(), 0),
                error_message=message,
            ))
    return len(rows)
