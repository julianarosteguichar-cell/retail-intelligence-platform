"""ETL orchestration."""

import json
from pathlib import Path
from sqlalchemy.engine import Engine

from retail_intelligence.etl.extract import extract_csv
from retail_intelligence.etl.load import load_products
from retail_intelligence.etl.transform import QualityReport, prepare_legacy_observations, transform_products


def run_pipeline(source: Path, engine: Engine, report_path: Path | None = None) -> QualityReport:
    raw = extract_csv(source)
    clean, report = transform_products(prepare_legacy_observations(raw, "demo_snapshot"))
    load_products(clean, engine)
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return report
