"""Single command for scheduled or manual supervised pipeline execution."""

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.config import settings
from retail_intelligence.collectors.bestbuy import BestBuyCollector
from retail_intelligence.database import create_db_engine
from retail_intelligence.history import generate_history
from retail_intelligence.logging_config import configure_logging
from retail_intelligence.orchestration import csv_provider, run_pipeline


def generated_provider(start: date, end: date, seed: int):
    def provide() -> pd.DataFrame:
        base = pd.read_csv(settings.raw_data_path)
        return generate_history(base, start, end, seed)
    return provide


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the supervised Retail Intelligence pipeline")
    parser.add_argument("--collector", choices=["demo", "bestbuy"], default="demo")
    parser.add_argument("--input", type=Path, help="Load an existing CSV instead of generating demo observations")
    parser.add_argument("--source", default=None)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    logger = configure_logging()
    if args.collector == "bestbuy":
        if args.input:
            parser.error("--input is only available with --collector demo")
        if not settings.bestbuy_enabled:
            parser.error("Best Buy collector is disabled. Set BESTBUY_ENABLED=true after configuring credentials.")
        collector = BestBuyCollector(logger=logger)
        summary = run_pipeline(create_db_engine(), collector.source, collector=collector, logger=logger)
    else:
        end = args.end or date.today()
        start = args.start or (end - timedelta(days=max(args.days, 1) - 1))
        provider = csv_provider(args.input) if args.input else generated_provider(start, end, args.seed)
        summary = run_pipeline(create_db_engine(), args.source or settings.default_source, provider, logger=logger)
    print(json.dumps(summary, ensure_ascii=False, default=str))
    raise SystemExit(0 if summary["status"] in {"success", "partial_success"} else 1)
