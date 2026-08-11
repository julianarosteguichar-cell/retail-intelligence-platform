"""Read-only data access for current and historical dashboard consumers."""

import pandas as pd
from sqlalchemy.engine import Engine

from retail_intelligence.migrations import migrate_database


HISTORY_COLUMNS = [
    "product", "brand", "category", "model", "retailer", "price", "url",
    "currency", "observed_at", "loaded_at", "source", "external_product_id", "stock", "image_url",
]


def get_price_history(engine: Engine) -> pd.DataFrame:
    migrate_database(engine)
    query = "SELECT " + ", ".join(HISTORY_COLUMNS) + " FROM product_prices"
    with engine.connect() as connection:
        return pd.read_sql(query, connection, parse_dates=["observed_at", "loaded_at"])


def get_product_prices(engine: Engine) -> pd.DataFrame:
    """Return the latest observation for every canonical product-retailer pair."""
    history = get_price_history(engine)
    if history.empty:
        return history.drop(columns=["loaded_at"], errors="ignore")
    ordered = history.sort_values(["observed_at", "loaded_at"]).copy()
    legacy = ordered["external_product_id"].astype("string").str.startswith("legacy:", na=False)
    ordered["_identity_source"] = ordered["source"].where(~legacy, "legacy_demo")
    ordered["_identity_product"] = ordered["external_product_id"].where(~legacy, ordered["model"])
    current = ordered.drop_duplicates(
        subset=["_identity_source", "_identity_product", "retailer"], keep="last"
    ).drop(columns=["_identity_source", "_identity_product"])
    return current.drop(columns=["loaded_at"]).reset_index(drop=True)


def get_pipeline_runs(engine: Engine, limit: int = 100) -> pd.DataFrame:
    migrate_database(engine)
    query = """
        SELECT run_id, started_at, finished_at, duration_seconds, status, source,
               requests_made, pages_processed, received, normalized, inserted,
               duplicates_skipped, rejected, error_message, process_version
        FROM pipeline_runs ORDER BY started_at DESC LIMIT :limit
    """
    with engine.connect() as connection:
        return pd.read_sql(query, connection, params={"limit": limit}, parse_dates=["started_at", "finished_at"])


def get_system_status(engine: Engine) -> dict[str, object]:
    history = get_price_history(engine)
    runs = get_pipeline_runs(engine, 100)
    latest = runs.iloc[0] if not runs.empty else None
    recent_errors = int(runs["status"].eq("failed").sum()) if not runs.empty else 0
    return {
        "last_data_update": history["loaded_at"].max() if not history.empty else None,
        "last_run_status": latest["status"] if latest is not None else "not_available",
        "total_observations": int(len(history)),
        "maximum_observation_date": history["observed_at"].max() if not history.empty else None,
        "recent_errors": recent_errors,
    }
