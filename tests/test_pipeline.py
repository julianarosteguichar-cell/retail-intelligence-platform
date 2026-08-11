import json
import pandas as pd
from sqlalchemy import inspect

from retail_intelligence.etl.pipeline import run_pipeline
from retail_intelligence.quality import load_quality_report


def test_pipeline_loads_database_and_writes_report(tmp_path, memory_engine):
    source = tmp_path / "input.csv"
    report_path = tmp_path / "report.json"
    pd.DataFrame([{"product": "Nexora Neo", "brand": "Nexora", "category": "Tablets",
                   "model": "NE-1", "retailer": "ByteStore", "price": 450,
                   "url": "https://example.invalid/ne-1", "observed_at": "2026-02-01"}]).to_csv(source, index=False)
    report = run_pipeline(source, memory_engine, report_path)
    with memory_engine.connect() as connection:
        loaded = pd.read_sql("SELECT * FROM product_prices", connection)
    assert len(loaded) == 1
    assert report.output_rows == 1
    assert json.loads(report_path.read_text())["output_rows"] == 1
    assert any(item["name"] == "uq_external_price_observation" for item in inspect(memory_engine).get_unique_constraints("product_prices"))
    quality = load_quality_report(report_path)
    assert quality["validity_rate"] == 100
    assert quality["rejection_reasons"] == {}


def test_missing_quality_report_has_safe_defaults(tmp_path):
    report = load_quality_report(tmp_path / "missing.json")
    assert report["input_rows"] == 0
    assert report["validity_rate"] == 0
