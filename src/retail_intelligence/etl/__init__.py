"""ETL public API with lazy imports to keep components independently reusable."""


def run_pipeline(*args, **kwargs):
    from retail_intelligence.etl.pipeline import run_pipeline as _run_pipeline

    return _run_pipeline(*args, **kwargs)


__all__ = ["run_pipeline"]
