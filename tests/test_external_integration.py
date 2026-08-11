from datetime import datetime, timezone

from retail_intelligence.collectors.bestbuy import BestBuyCollector
from retail_intelligence.logging_config import configure_logging
from retail_intelligence.orchestration import run_pipeline
from retail_intelligence.repositories import get_pipeline_runs, get_price_history

from test_bestbuy_collector import FakeResponse, FakeSession, payload


def make_collector(tmp_path):
    return BestBuyCollector(
        api_key="not-a-real-key", categories=("category1",), max_pages=1,
        session=FakeSession([FakeResponse(payload=payload())]), logger=configure_logging(tmp_path),
        sleep=lambda _: None, now=lambda: datetime(2026, 7, 15, tzinfo=timezone.utc),
    )


def test_collector_pipeline_tracks_metrics_and_is_idempotent(memory_engine, tmp_path):
    first = run_pipeline(memory_engine, "bestbuy_products_api", collector=make_collector(tmp_path),
                         max_retries=0, logger=configure_logging(tmp_path))
    second = run_pipeline(memory_engine, "bestbuy_products_api", collector=make_collector(tmp_path),
                          max_retries=0, logger=configure_logging(tmp_path))
    assert first["inserted"] == 1
    assert second["inserted"] == 0
    assert second["duplicates_skipped"] == 1
    assert len(get_price_history(memory_engine)) == 1
    runs = get_pipeline_runs(memory_engine)
    assert runs["requests_made"].tolist() == [1, 1]
    assert runs["normalized"].tolist() == [1, 1]


def test_collector_failure_is_tracked_without_exposing_key(memory_engine, tmp_path):
    collector = BestBuyCollector(
        api_key="secret-test-key", categories=("category1",), max_pages=1,
        session=FakeSession([FakeResponse(status=401, payload={})]), logger=configure_logging(tmp_path),
        sleep=lambda _: None,
    )
    result = run_pipeline(memory_engine, collector.source, collector=collector, max_retries=0,
                          logger=configure_logging(tmp_path))
    run = get_pipeline_runs(memory_engine).iloc[0]
    assert result["status"] == "failed"
    assert run["requests_made"] == 1
    assert "secret-test-key" not in (run["error_message"] or "")
