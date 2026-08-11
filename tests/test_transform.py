import pandas as pd
import pytest

from retail_intelligence.etl.transform import transform_products


def test_transform_normalizes_validates_and_deduplicates():
    raw = pd.DataFrame([
        {"product": "Auron Air", "brand": " AURON ", "category": "laptops", "model": "AU-1",
         "retailer": "NovaMarket", "price": "999.90", "url": "https://example.invalid/au-1", "observed_at": "2026-01-01"},
        {"product": "Auron Air", "brand": "Auron", "category": "Laptops", "model": "AU-1",
         "retailer": "NovaMarket", "price": 1000, "url": "https://example.invalid/au-1", "observed_at": "2026-01-01"},
        {"product": "Bad", "brand": "Auron", "category": "Laptops", "model": "BAD",
         "retailer": "NovaMarket", "price": -5, "url": "invalid", "observed_at": "2026-01-01"},
    ])
    raw["currency"] = "USD"
    raw["source"] = "test"
    raw["external_product_id"] = ["AU-1", "AU-1", "BAD"]
    clean, report = transform_products(raw)
    assert len(clean) == 1
    assert clean.iloc[0]["brand"] == "Auron"
    assert clean.iloc[0]["category"] == "Laptops"
    assert report.removed_invalid == 1
    assert report.removed_duplicates == 1
    assert report.rejection_reasons == {"Invalid price": 1, "Invalid URL": 1}


def test_transform_requires_schema():
    with pytest.raises(ValueError, match="Missing required columns"):
        transform_products(pd.DataFrame({"product": ["x"]}))
