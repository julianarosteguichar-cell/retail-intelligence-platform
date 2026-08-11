import math

import pandas as pd
import pytest

from retail_intelligence.etl.transform import transform_products


def canonical(price, currency="USD", brand="HP"):
    return {
        "product": "Notebook Pro", "brand": brand, "category": "Laptops", "model": "NB-1",
        "retailer": "External Retailer", "price": price, "currency": currency,
        "url": "https://example.invalid/product", "observed_at": "2026-07-15",
        "source": "external_test", "external_product_id": "SKU-1",
    }


@pytest.mark.parametrize("price", [-1, 0, math.nan, math.inf, -math.inf])
def test_invalid_prices_are_rejected(price):
    clean, report = transform_products(pd.DataFrame([canonical(price)]))
    assert clean.empty
    assert report.rejection_reasons["Invalid price"] == 1


def test_high_ars_price_is_valid_and_acronym_brand_is_preserved():
    clean, report = transform_products(pd.DataFrame([canonical(25_000_000, "ARS", "HP")]))
    assert report.removed_invalid == 0
    assert clean.iloc[0]["price"] == 25_000_000
    assert clean.iloc[0]["brand"] == "HP"


@pytest.mark.parametrize("currency", [None, "", "ZZZ"])
def test_missing_or_unsupported_currency_is_rejected(currency):
    clean, report = transform_products(pd.DataFrame([canonical(100, currency)]))
    assert clean.empty
    assert report.rejection_reasons["Unsupported or missing currency"] == 1


@pytest.mark.parametrize("brand", ["HP", "LG", "JBL", "ASUS"])
def test_known_brand_acronyms_are_preserved(brand):
    clean, _ = transform_products(pd.DataFrame([canonical(100, "USD", brand)]))
    assert clean.iloc[0]["brand"] == brand
