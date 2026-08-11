"""Incremental ingestion that preserves historical observations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine

from retail_intelligence.etl.transform import prepare_legacy_observations, transform_products
from retail_intelligence.migrations import migrate_database
from retail_intelligence.models import ProductPrice


@dataclass(frozen=True)
class IncrementalReport:
    received: int
    normalized: int
    inserted: int
    duplicates_skipped: int
    rejected: int

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


def _insert_records(engine: Engine, records: list[dict[str, object]]) -> int:
    if not records:
        return 0
    with engine.begin() as connection:
        dialect = connection.dialect.name
        if dialect == "sqlite":
            inserted = 0
            for offset in range(0, len(records), 100):
                statement = sqlite_insert(ProductPrice).values(records[offset:offset + 100]).on_conflict_do_nothing(
                    index_elements=["source", "external_product_id", "retailer", "observed_at"]
                )
                result = connection.execute(statement)
                inserted += max(int(result.rowcount or 0), 0)
            return inserted
        if dialect == "mysql":
            inserted = 0
            for offset in range(0, len(records), 1000):
                result = connection.execute(mysql_insert(ProductPrice).values(records[offset:offset + 1000]).prefix_with("IGNORE"))
                inserted += max(int(result.rowcount or 0), 0)
            return inserted

        existing = set(connection.execute(select(
            ProductPrice.source, ProductPrice.external_product_id, ProductPrice.retailer, ProductPrice.observed_at
        )).all())
        new_records = [record for record in records if (
            record["source"], record["external_product_id"], record["retailer"], record["observed_at"]
        ) not in existing]
        if new_records:
            connection.execute(ProductPrice.__table__.insert(), new_records)
        return len(new_records)


def ingest_incremental(
    frame: pd.DataFrame,
    engine: Engine,
    source: str = "demo_history",
    report_path: Path | None = None,
) -> IncrementalReport:
    migrate_database(engine)
    prepared = prepare_legacy_observations(frame, source)
    clean, quality = transform_products(prepared)
    records = clean.to_dict(orient="records")
    inserted = _insert_records(engine, records)
    duplicates = quality.removed_duplicates + len(clean) - inserted
    report = IncrementalReport(len(frame), len(clean), inserted, duplicates, quality.removed_invalid)
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return report


def ingest_csv(
    path: Path, engine: Engine, source: str = "demo_history", report_path: Path | None = None
) -> IncrementalReport:
    if not path.exists():
        raise FileNotFoundError(f"Historical input not found: {path}")
    return ingest_incremental(pd.read_csv(path), engine, source, report_path)
