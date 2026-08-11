"""Load a historical CSV incrementally into the configured database."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.config import settings
from retail_intelligence.database import create_db_engine
from retail_intelligence.incremental import ingest_csv


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=settings.history_data_path)
    parser.add_argument("--source", default="demo_history")
    args = parser.parse_args()
    report = ingest_csv(args.input, create_db_engine(), args.source, settings.incremental_report_path)
    print(f"Incremental load completed: {report.to_dict()}")
