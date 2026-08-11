"""Load transformed observations into the relational database."""

import pandas as pd
from sqlalchemy.engine import Engine

from retail_intelligence.incremental import _insert_records
from retail_intelligence.migrations import migrate_database


def load_products(frame: pd.DataFrame, engine: Engine, source: str = "demo_snapshot") -> int:
    """Insert new observations without replacing historical data."""
    migrate_database(engine)
    prepared = frame.copy()
    if "source" not in prepared:
        prepared["source"] = "demo"
    return _insert_records(engine, prepared.to_dict(orient="records"))
