import pandas as pd

from retail_intelligence.logging_config import configure_logging
from retail_intelligence.orchestration import run_pipeline
from retail_intelligence.repositories import get_pipeline_runs, get_price_history


def valid_frame():
    return pd.DataFrame([{
        "product": "Auron Air", "brand": "Auron", "category": "Laptops", "model": "AU-1",
        "retailer": "NovaMarket", "price": 100, "url": "https://example.invalid/au-1",
        "observed_at": "2026-01-01",
    }])


def test_complete_pipeline_tracks_metrics_and_preserves_idempotency(memory_engine, tmp_path):
    logger = configure_logging(tmp_path)
    first = run_pipeline(memory_engine, "test", valid_frame, max_retries=0, logger=logger)
    second = run_pipeline(memory_engine, "test", valid_frame, max_retries=0, logger=logger)
    assert first["status"] == "success"
    assert first["inserted"] == 1
    assert second["inserted"] == 0
    assert second["duplicates_skipped"] == 1
    assert len(get_price_history(memory_engine)) == 1
    runs = get_pipeline_runs(memory_engine)
    assert len(runs) == 2
    assert set(runs["status"]) == {"success"}


def test_pipeline_failure_is_persisted_and_never_left_running(memory_engine, tmp_path):
    def failing_provider():
        raise ValueError("controlled validation failure")

    result = run_pipeline(memory_engine, "test_failure", failing_provider, max_retries=0,
                          logger=configure_logging(tmp_path))
    runs = get_pipeline_runs(memory_engine)
    assert result["status"] == "failed"
    assert runs.iloc[0]["status"] == "failed"
    assert "controlled validation failure" in runs.iloc[0]["error_message"]
    assert not runs["status"].eq("running").any()
