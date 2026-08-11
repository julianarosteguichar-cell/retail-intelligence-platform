"""Single supervised entry point for validation and incremental loading."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Callable

import pandas as pd
from sqlalchemy.exc import OperationalError
from sqlalchemy.engine import Engine

from retail_intelligence.config import settings
from retail_intelligence.collectors.base import Collector
from retail_intelligence.collectors.exceptions import CollectorError
from retail_intelligence.incremental import ingest_incremental
from retail_intelligence.logging_config import configure_logging, log_event, sanitize
from retail_intelligence.migrations import migrate_database
from retail_intelligence.run_tracking import fail_stale_running_runs, finish_run, start_run


def run_pipeline(
    engine: Engine,
    source: str,
    data_provider: Callable[[], pd.DataFrame] | None = None,
    collector: Collector | None = None,
    max_retries: int | None = None,
    retry_wait_seconds: float | None = None,
    logger: logging.Logger | None = None,
) -> dict[str, object]:
    logger = logger or configure_logging()
    retries = settings.pipeline_max_retries if max_retries is None else max_retries
    wait = settings.pipeline_retry_wait_seconds if retry_wait_seconds is None else retry_wait_seconds
    migrate_database(engine)
    fail_stale_running_runs(engine, settings.run_stale_after_minutes)
    run_id = start_run(engine, source, settings.process_version)
    empty_metrics = {
        "requests_made": 0, "pages_processed": 0, "received": 0, "normalized": 0,
        "inserted": 0, "duplicates_skipped": 0, "rejected": 0,
    }
    log_event(logger, logging.INFO, "pipeline_started", "Pipeline execution started", run_id, source=source)
    try:
        if collector is not None:
            collection = collector.collect(run_id)
            frame = collection.data
            collection_metrics = collection.metrics.to_dict()
        elif data_provider is not None:
            frame = data_provider()
            collection_metrics = {"requests_made": 0, "pages_processed": 0}
        else:
            raise ValueError("A data_provider or collector is required")
        log_event(logger, logging.INFO, "data_received", "Input data received", run_id, records=len(frame))
        for attempt in range(retries + 1):
            try:
                report = ingest_incremental(frame, engine, source)
                break
            except OperationalError:
                if attempt >= retries:
                    raise
                delay = wait * (2 ** attempt)
                log_event(logger, logging.WARNING, "retry_scheduled", "Recoverable database error; retry scheduled", run_id,
                          attempt=attempt + 1, wait_seconds=delay)
                time.sleep(delay)
        ingestion_metrics = report.to_dict()
        if collector is not None:
            metrics = {
                **collection_metrics,
                "normalized": collection_metrics["normalized"],
                "inserted": ingestion_metrics["inserted"],
                "duplicates_skipped": ingestion_metrics["duplicates_skipped"],
                "rejected": collection_metrics["rejected"] + ingestion_metrics["rejected"],
            }
        else:
            metrics = {**collection_metrics, **ingestion_metrics}
        status = "partial_success" if metrics["rejected"] else "success"
        finish_run(engine, run_id, status, metrics)
        log_event(logger, logging.INFO, "pipeline_finished", "Pipeline execution completed", run_id, status=status, **metrics)
        return {"run_id": run_id, "status": status, **metrics, "error": None}
    except Exception as exc:
        if collector is not None:
            empty_metrics.update(getattr(collector, "runtime_metrics", {}))
        category = exc.category if isinstance(exc, CollectorError) else (
            "validation" if isinstance(exc, (ValueError, FileNotFoundError)) else
            ("database" if isinstance(exc, OperationalError) else "unexpected")
        )
        try:
            safe_error = str(sanitize(str(exc)))
            finish_run(engine, run_id, "failed", empty_metrics, safe_error)
        finally:
            log_event(logger, logging.ERROR, "pipeline_failed", "Pipeline execution failed", run_id,
                      error_category=category, error_type=type(exc).__name__)
            logger.exception("Technical pipeline failure", extra={"event": "pipeline_exception", "run_id": run_id, "context": {"category": category}})
        return {"run_id": run_id, "status": "failed", **empty_metrics, "error": f"Pipeline failed ({category}): {safe_error}"}


def csv_provider(path: Path) -> Callable[[], pd.DataFrame]:
    def provide() -> pd.DataFrame:
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")
        return pd.read_csv(path)
    return provide
