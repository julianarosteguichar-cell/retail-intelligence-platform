import pandas as pd

from retail_intelligence.analytics import (
    FilterSelection,
    calculate_kpis,
    compare_model,
    filter_products,
    price_gaps,
)


def sample_data():
    frame = pd.DataFrame([
        {"product": "Orbyte Core", "model": "OR-1", "brand": "Orbyte", "category": "Monitors", "retailer": "A", "price": 300},
        {"product": "Orbyte Core", "model": "OR-1", "brand": "Orbyte", "category": "Monitors", "retailer": "B", "price": 375},
        {"product": "Lumexa Pro", "model": "LU-1", "brand": "Lumexa", "category": "Cameras", "retailer": "A", "price": 1000},
    ])
    frame["source"] = ["demo", "external", "demo"]
    frame["currency"] = ["USD", "USD", "ARS"]
    return frame


def test_kpis_and_price_gaps():
    data = sample_data()
    kpis = calculate_kpis(data)
    gaps = price_gaps(data)
    assert kpis["records"] == 3
    assert kpis["products"] == 2
    assert kpis["models"] == 2
    assert kpis["retailers"] == 2
    assert gaps.iloc[0]["price_gap"] == 75
    assert gaps.iloc[0]["gap_pct"] == 25


def test_filters_combine_dimensions_price_and_literal_search():
    selection = FilterSelection(
        brands=("Orbyte",), categories=("Monitors",), retailers=("B",),
        minimum_price=350, maximum_price=400, search="OR-1",
    )
    result = filter_products(sample_data(), selection)
    assert len(result) == 1
    assert result.iloc[0]["price"] == 375
    assert filter_products(sample_data(), FilterSelection(search="[missing" )).empty


def test_filters_source_and_currency_prevent_mixed_money():
    result = filter_products(sample_data(), FilterSelection(sources=("external",), currencies=("USD",)))
    assert len(result) == 1
    assert result.iloc[0]["source"] == "external"
    assert result["currency"].nunique() == 1


def test_comparator_handles_competitive_spread_and_missing_model():
    metrics, detail = compare_model(sample_data(), "OR-1")
    assert metrics == {
        "retailers": 2, "minimum_price": 300.0, "maximum_price": 375.0,
        "average_price": 337.5, "absolute_difference": 75.0, "percentage_difference": 25.0,
    }
    assert detail["retailer"].tolist() == ["A", "B"]
    empty_metrics, empty_detail = compare_model(sample_data(), "UNKNOWN")
    assert empty_metrics["percentage_difference"] == 0
    assert empty_detail.empty
