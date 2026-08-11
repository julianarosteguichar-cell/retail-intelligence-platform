from datetime import date

import pandas as pd
from sqlalchemy import inspect, text

from retail_intelligence.incremental import ingest_incremental
from retail_intelligence.repositories import get_price_history


def observation(price=100.0, observed_at="2026-01-01"):
    return {
        "product": "Auron Air", "brand": "Auron", "category": "Laptops", "model": "AU-1",
        "retailer": "NovaMarket", "price": price, "url": "https://example.invalid/au-1",
        "observed_at": observed_at,
    }


def test_incremental_ingestion_is_idempotent_and_unique(memory_engine):
    frame = pd.DataFrame([observation()])
    first = ingest_incremental(frame, memory_engine, "test")
    second = ingest_incremental(frame, memory_engine, "test")
    assert first.inserted == 1
    assert second.inserted == 0
    assert second.duplicates_skipped == 1
    assert len(get_price_history(memory_engine)) == 1
    constraints = inspect(memory_engine).get_unique_constraints("product_prices")
    assert any(set(item["column_names"]) == {"source", "external_product_id", "retailer", "observed_at"} for item in constraints)


def test_incremental_reports_new_duplicate_and_rejected_rows(memory_engine):
    initial = pd.DataFrame([observation()])
    ingest_incremental(initial, memory_engine)
    batch = pd.DataFrame([
        observation(), observation(105, "2026-01-02"), observation(-1, "2026-01-03")
    ])
    report = ingest_incremental(batch, memory_engine)
    assert report.to_dict() == {"received": 3, "normalized": 2, "inserted": 1, "duplicates_skipped": 1, "rejected": 1}
    history = get_price_history(memory_engine)
    assert history["observed_at"].dt.date.tolist() == [date(2026, 1, 1), date(2026, 1, 2)]


def test_migration_preserves_legacy_rows(memory_engine):
    with memory_engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE product_prices (
                id INTEGER PRIMARY KEY, product VARCHAR(180) NOT NULL, brand VARCHAR(80) NOT NULL,
                category VARCHAR(80) NOT NULL, model VARCHAR(80) NOT NULL, retailer VARCHAR(80) NOT NULL,
                price NUMERIC(12,2) NOT NULL, url VARCHAR(500) NOT NULL, observed_at DATE NOT NULL,
                loaded_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                CONSTRAINT uq_product_snapshot UNIQUE (model, retailer, observed_at)
            )
        """))
        connection.execute(text("""
            INSERT INTO product_prices (product, brand, category, model, retailer, price, url, observed_at)
            VALUES ('Auron Air', 'Auron', 'Laptops', 'AU-1', 'NovaMarket', 100, 'https://example.invalid/au-1', '2026-01-01')
        """))
    history = get_price_history(memory_engine)
    assert len(history) == 1
    assert history.iloc[0]["source"] == "demo"
    assert history.iloc[0]["currency"] == "USD"
    assert history.iloc[0]["external_product_id"] == "legacy:AU-1"


def test_external_identity_allows_same_model_from_different_sources(memory_engine):
    frame = pd.DataFrame([observation()])
    first = ingest_incremental(frame.assign(external_product_id="SKU-1", currency="USD", source="source_a"), memory_engine, "source_a")
    second = ingest_incremental(frame.assign(external_product_id="SKU-2", currency="USD", source="source_b"), memory_engine, "source_b")
    assert first.inserted == second.inserted == 1
    assert len(get_price_history(memory_engine)) == 2
