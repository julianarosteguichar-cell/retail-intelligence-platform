from datetime import date
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook
import pytest

from retail_intelligence.export import to_excel_bytes
from retail_intelligence.history import generate_history, historical_metrics, historical_rankings, period_variation


def history_frame(prices):
    return pd.DataFrame({
        "product": ["Auron Air"] * len(prices), "model": ["AU-1"] * len(prices),
        "retailer": ["NovaMarket"] * len(prices), "price": prices,
        "observed_at": pd.date_range("2026-01-01", periods=len(prices)),
    })


def test_historical_metrics_variations_and_extremes():
    metrics = historical_metrics(history_frame([100, 90, 120]))
    assert metrics["current_price"] == 120
    assert metrics["previous_price"] == 90
    assert metrics["minimum_price"] == 90
    assert metrics["maximum_price"] == 120
    assert metrics["absolute_change"] == 30
    assert metrics["percentage_change"] == pytest.approx(100 / 3)
    assert metrics["change_count"] == 2
    assert period_variation(history_frame([100, 90, 120])) == {"absolute": 20.0, "percentage": 20.0}


def test_single_observation_and_zero_price_are_safe():
    single = historical_metrics(history_frame([0]))
    assert single["previous_price"] == 0
    assert single["percentage_change"] == 0
    assert single["change_count"] == 0
    assert period_variation(history_frame([0, 10]))["percentage"] == 0


def test_demo_history_is_deterministic_across_incremental_batches():
    base = pd.DataFrame([{
        "product": "Auron Air", "brand": "Auron", "category": "Laptops", "model": "AU-1",
        "retailer": "NovaMarket", "price": 100, "url": "https://example.invalid/au-1",
    }])
    complete = generate_history(base, date(2026, 1, 1), date(2026, 4, 1))
    batch = generate_history(base, date(2026, 4, 1), date(2026, 4, 1))
    assert len(complete) == 91
    assert complete.iloc[-1]["price"] == batch.iloc[0]["price"]
    assert (complete["price"] > 0).all()


def test_rankings_and_historical_excel_export():
    rankings = historical_rankings(history_frame([100, 90, 110]))
    assert not rankings["increases"].empty
    worksheet = load_workbook(BytesIO(to_excel_bytes(history_frame([100, 110]))))["Product Prices"]
    assert worksheet.max_row == 3
