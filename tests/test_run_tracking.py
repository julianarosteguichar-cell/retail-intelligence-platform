from sqlalchemy import select

from retail_intelligence.models import PipelineRun
from retail_intelligence.run_tracking import finish_run, start_run


def test_run_transitions_from_running_to_success(memory_engine):
    run_id = start_run(memory_engine, "test_source", "test-version")
    with memory_engine.connect() as connection:
        assert connection.execute(select(PipelineRun.status).where(PipelineRun.run_id == run_id)).scalar_one() == "running"

    finish_run(memory_engine, run_id, "success", {
        "received": 10, "inserted": 7, "duplicates_skipped": 2, "rejected": 1,
    })
    with memory_engine.connect() as connection:
        run = connection.execute(select(PipelineRun).where(PipelineRun.run_id == run_id)).one()
    assert run.status == "success"
    assert run.received == 10
    assert run.inserted == 7
    assert run.finished_at is not None
    assert run.duration_seconds >= 0
