"""Idempotent schema migrations that preserve existing observations."""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine

from retail_intelligence.config import settings
from retail_intelligence.models import Base, PipelineRun, ProductPrice

PRODUCT_COLUMNS = {"currency", "external_product_id", "stock", "image_url"}
RUN_METRIC_COLUMNS = {"requests_made", "pages_processed", "normalized"}


def _sqlite_rebuild_product_prices(connection: Connection, columns: set[str]) -> None:
    """Replace the legacy SQLite table inside one transaction after a count check."""
    legacy_table = "product_prices_schema_backup"
    connection.execute(text(f"DROP TABLE IF EXISTS {legacy_table}"))
    old_count = connection.execute(text("SELECT COUNT(*) FROM product_prices")).scalar_one()
    connection.execute(text(f"ALTER TABLE product_prices RENAME TO {legacy_table}"))

    # Named indexes follow a renamed SQLite table and would collide with the new ones.
    for index in inspect(connection).get_indexes(legacy_table):
        if index.get("name"):
            connection.execute(text(f'DROP INDEX IF EXISTS "{index["name"]}"'))
    ProductPrice.__table__.create(connection)

    source = "COALESCE(NULLIF(TRIM(source), ''), :legacy_source)" if "source" in columns else ":legacy_source"
    currency = "COALESCE(NULLIF(UPPER(TRIM(currency)), ''), :demo_currency)" if "currency" in columns else ":demo_currency"
    external_id = (
        "COALESCE(NULLIF(TRIM(external_product_id), ''), 'legacy:' || model)"
        if "external_product_id" in columns else "'legacy:' || model"
    )
    stock = "stock" if "stock" in columns else "NULL"
    image_url = "image_url" if "image_url" in columns else "NULL"
    connection.execute(text(f"""
        INSERT INTO product_prices (
            id, product, brand, category, model, retailer, price, currency, url,
            observed_at, source, external_product_id, stock, image_url, loaded_at
        )
        SELECT id, product, brand, category, model, retailer, price, {currency}, url,
            observed_at, {source}, {external_id}, {stock}, {image_url}, loaded_at
        FROM {legacy_table}
    """), {"demo_currency": settings.demo_currency, "legacy_source": "legacy_demo"})
    new_count = connection.execute(text("SELECT COUNT(*) FROM product_prices")).scalar_one()
    if new_count != old_count:
        raise RuntimeError(f"Migration count mismatch: expected {old_count}, copied {new_count}")
    connection.execute(text(f"DROP TABLE {legacy_table}"))


def _add_pipeline_metrics(connection: Connection, columns: set[str]) -> list[str]:
    changes: list[str] = []
    for column in sorted(RUN_METRIC_COLUMNS - columns):
        connection.execute(text(f"ALTER TABLE pipeline_runs ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0"))
        changes.append(f"added pipeline_runs.{column}")
    return changes


def migrate_database(engine: Engine) -> list[str]:
    """Bring a database to the external-source schema without deleting observations."""
    changes: list[str] = []
    with engine.begin() as connection:
        inspector = inspect(connection)
        tables = set(inspector.get_table_names())
        if "product_prices" not in tables:
            ProductPrice.__table__.create(connection)
            changes.append("created product_prices")
        else:
            columns = {column["name"] for column in inspector.get_columns("product_prices")}
            constraints = inspector.get_unique_constraints("product_prices")
            identities = {tuple(item.get("column_names") or ()) for item in constraints}
            canonical_identity = ("source", "external_product_id", "retailer", "observed_at")
            needs_rebuild = not PRODUCT_COLUMNS.issubset(columns) or canonical_identity not in identities
            if needs_rebuild and connection.dialect.name == "sqlite":
                _sqlite_rebuild_product_prices(connection, columns)
                changes.append("rebuilt product_prices with canonical external identity")
            elif needs_rebuild:
                # MySQL-compatible forward migration; legacy uniqueness is retained for safety.
                additions = {
                    "currency": "VARCHAR(3) NULL",
                    "external_product_id": "VARCHAR(180) NULL",
                    "stock": "VARCHAR(32) NULL",
                    "image_url": "VARCHAR(500) NULL",
                }
                for column in sorted(PRODUCT_COLUMNS - columns):
                    connection.execute(text(f"ALTER TABLE product_prices ADD COLUMN {column} {additions[column]}"))
                connection.execute(text("UPDATE product_prices SET currency=:currency WHERE currency IS NULL OR currency=''"),
                                   {"currency": settings.demo_currency})
                connection.execute(text("UPDATE product_prices SET external_product_id=CONCAT('legacy:', model) WHERE external_product_id IS NULL OR external_product_id=''"))
                connection.execute(text("ALTER TABLE product_prices MODIFY currency VARCHAR(3) NOT NULL, MODIFY external_product_id VARCHAR(180) NOT NULL"))
                connection.execute(text("ALTER TABLE product_prices ADD CONSTRAINT uq_external_price_observation UNIQUE (source, external_product_id, retailer, observed_at)"))
                changes.append("extended product_prices with canonical external identity")

        if "pipeline_runs" not in tables:
            PipelineRun.__table__.create(connection)
            changes.append("created pipeline_runs")
        else:
            run_columns = {column["name"] for column in inspect(connection).get_columns("pipeline_runs")}
            changes.extend(_add_pipeline_metrics(connection, run_columns))

        legacy_sources = connection.execute(text(
            "SELECT COUNT(*) FROM product_prices WHERE external_product_id LIKE 'legacy:%' AND source <> 'demo'"
        )).scalar_one()
        if legacy_sources:
            connection.execute(text(
                "UPDATE product_prices SET source='demo' WHERE external_product_id LIKE 'legacy:%'"
            ))
            changes.append(f"normalized {legacy_sources} legacy observation sources to demo")

        # Creates any other metadata objects without altering existing tables.
        Base.metadata.create_all(connection)
    return changes
