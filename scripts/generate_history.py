"""Generate deterministic synthetic historical price observations."""

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.config import settings
from retail_intelligence.history import generate_history


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=settings.history_data_path)
    args = parser.parse_args()
    end = args.end or date.today()
    start = args.start or (end - timedelta(days=args.days - 1))
    base = pd.read_csv(settings.raw_data_path)
    history = generate_history(base, start, end, args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    history.to_csv(args.output, index=False)
    print(f"Generated {len(history)} observations from {start} to {end} at {args.output}")
