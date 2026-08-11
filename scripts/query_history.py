"""Print a concise historical database summary."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.database import create_db_engine
from retail_intelligence.repositories import get_price_history


if __name__ == "__main__":
    history = get_price_history(create_db_engine())
    print({
        "observations": len(history),
        "models": int(history["model"].nunique()),
        "retailers": int(history["retailer"].nunique()),
        "first_observation": str(history["observed_at"].min().date()) if not history.empty else None,
        "last_observation": str(history["observed_at"].max().date()) if not history.empty else None,
    })
