"""Command-line entry point for the ETL pipeline."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.config import settings
from retail_intelligence.database import create_db_engine
from retail_intelligence.etl import run_pipeline


if __name__ == "__main__":
    report = run_pipeline(settings.raw_data_path, create_db_engine(), settings.quality_report_path)
    print(f"ETL completed: {report.to_dict()}")
